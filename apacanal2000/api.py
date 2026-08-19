from __future__ import annotations
import logging
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from bs4 import BeautifulSoup, Tag
#from curl_cffi.requests import AsyncSession

import json
from urllib.parse import urlencode
from aiohttp import ClientSession
from .const import BASE_URL
from .exceptions import ApiError, LoginError, SessionExpired

FLARESOLVERR_URL = "http://localhost:8191/v1"

from .const import BASE_URL
from .exceptions import ApiError, LoginError, SessionExpired
from .models import ClientInfo, Invoice

_LOGGER = logging.getLogger(__name__)
_LOGIN_PATH = "/login?ReturnUrl=%2Fservicii_online"
_CLIENT_DETAILS_PATH = "/servicii_online/index?handler=ContClientDetails"
_INVOICE_HISTORY_PATH = "/servicii_online/istoricfacturi"
_DATE_RE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
_MONEY_RE = re.compile(r"-?\d+(?:[\.,]\d+)?")
_CLIENT_ID_RE = re.compile(r"[?&]id_client=(\d+)")

class ApaCanalApi:
    def __init__(self, username: str, password: str, session: AsyncSession = None) -> None:
        self._username = username
        self._password = password
        self._session = session
        self._csrf = None
        self._logged = False

    async def _send_via_flaresolverr(self, method: str, url: str, post_data: dict[str, str] = None) -> str:
        """Trimite cererea prin FlareSolverr pentru a evita blocajele Cloudflare."""
        payload = {
            "cmd": f"request.{method.lower()}",
            "url": url,
            "maxTimeout": 60000,
        }
        
        if post_data:
            payload["postData"] = urlencode(post_data)

        try:
            async with self._session.post(FLARESOLVERR_URL, json=payload) as response:
                if response.status != 200:
                    raise ApiError(f"FlareSolverr returned HTTP {response.status}")
                
                data = await response.json()
                if data.get("status") != "ok":
                    raise ApiError(f"FlareSolverr error: {data.get('message')}")
                
                solution = data.get("solution", {})
                if solution.get("status") in (401, 403):
                    self._logged = False
                    raise SessionExpired(f"Portal returned HTTP {solution.get('status')}")

                return solution.get("response", "")
        except Exception as err:
            raise ApiError(f"Eroare la comunicarea cu FlareSolverr: {err}") from err

    async def _get(self, path: str) -> str:
        return await self._send_via_flaresolverr("GET", BASE_URL + path)

    async def _post(self, path: str, data: dict[str, str]) -> str:
        return await self._send_via_flaresolverr("POST", BASE_URL + path, post_data=data)

    # Restul metodelor (_load_login_page, async_login, etc.) rămân exact la fel!

    async def _load_login_page(self)->None:
        html=await self._get(_LOGIN_PATH)
        soup=BeautifulSoup(html,"html.parser")
        token=soup.find("input",{"name":"__RequestVerificationToken"})
        if not isinstance(token,Tag) or not token.get("value"):
            raise LoginError("CSRF token not found on login page.")
        self._csrf=str(token["value"])

    async def async_login(self)->None:
        await self._load_login_page()
        if not self._csrf: raise LoginError("Missing CSRF token.")
        html=await self._post(_LOGIN_PATH,{
            "__RequestVerificationToken":self._csrf,
            "UserName":self._username,
            "Password":self._password,
            "Remember":"false",
        })
        if "servicii_online" not in html.lower():
            raise LoginError("Authentication failed.")
        self._logged=True
        _LOGGER.debug("Apa Canal 2000 authentication succeeded.")

    async def ensure_logged(self)->None:
        if not self._logged:
            await self.async_login()

    @staticmethod
    def _parse_money(text:str)->float:
        match=_MONEY_RE.search(text.replace("\xa0"," "))
        if not match: raise ApiError(f"Could not parse monetary value: {text!r}")
        try: return float(Decimal(match.group(0).replace(" ","").replace(",",".")))
        except InvalidOperation as err: raise ApiError(f"Invalid monetary value: {text!r}") from err

    @staticmethod
    def _parse_date(text:str)->date:
        match=_DATE_RE.search(text)
        if not match: raise ApiError(f"Could not parse date: {text!r}")
        day,month,year=map(int,match.groups())
        try: return date(year,month,day)
        except ValueError as err: raise ApiError(f"Invalid date: {text!r}") from err

    async def async_get_client_details(self)->ClientInfo:
        await self.ensure_logged()
        html=await self._get(_CLIENT_DETAILS_PATH)
        soup=BeautifulSoup(html,"html.parser")
        title=soup.select_one(".blog-item .title")
        if title is None: raise ApiError("Client code element was not found.")
        code_match=re.search(r"Cod client:\s*(\d+)",title.get_text(" ",strip=True))
        if not code_match: raise ApiError("Client code could not be parsed.")
        client_code=code_match.group(1)
        name=""; balance=0.0
        for paragraph in soup.select(".blog-item p"):
            text=paragraph.get_text(" ",strip=True)
            if "Sold:" in text: balance=self._parse_money(text.split("Sold:",1)[1])
            elif not name and text: name=text
        link=soup.find("a",href=_CLIENT_ID_RE)
        if not isinstance(link,Tag): raise ApiError("Internal client id link was not found.")
        match=_CLIENT_ID_RE.search(str(link.get("href","")))
        if not match: raise ApiError("Internal client id could not be parsed.")
        return ClientInfo(int(match.group(1)),client_code,name,balance)

    @staticmethod
    def _parse_invoice(card:Tag)->Invoice:
        title=card.select_one(".title")
        if title is None: raise ApiError("Invoice number is missing.")
        number=title.get_text(" ",strip=True)
        issue=due=None; value=remaining=None
        for p in card.select("p"):
            text=p.get_text(" ",strip=True)
            if "Data factura:" in text: issue=ApaCanalApi._parse_date(text.split("Data factura:",1)[1])
            elif "Data scadenta:" in text: due=ApaCanalApi._parse_date(text.split("Data scadenta:",1)[1])
            elif "Valoare factura:" in text: value=ApaCanalApi._parse_money(text.split("Valoare factura:",1)[1])
            elif "Ramas de plata:" in text: remaining=ApaCanalApi._parse_money(text.split("Ramas de plata:",1)[1])
        if issue is None or due is None or value is None or remaining is None:
            raise ApiError(f"Incomplete invoice data for {number!r}.")
        link=card.select_one(".custom-link-small[data-type='1'][data-id]")
        invoice_id=str(link.get("data-id")) if isinstance(link,Tag) and link.get("data-id") else None
        return Invoice(number,issue,due,value,remaining,invoice_id)

    async def async_get_invoice_history(self,id_client:int,year:int=0)->list[Invoice]:
        await self.ensure_logged()
        path=f"{_INVOICE_HISTORY_PATH}?handler=IstoricFacturiDetails&id_an={year}&id_client={id_client}"
        html=await self._get(path)
        soup=BeautifulSoup(html,"html.parser")
        invoices=[]
        for card in soup.select(".blog-item .info-facturi"):
            parent=card.find_parent(class_="blog-item")
            container=parent if isinstance(parent,Tag) else card
            try: invoices.append(self._parse_invoice(container))
            except ApiError:
                _LOGGER.warning("Skipping an invoice card that could not be parsed.",exc_info=True)
        return invoices
    
    async def async_download_invoice_pdf(self, invoice_id: str, save_path: str) -> bool:
        await self.ensure_logged()
        url = f"{BASE_URL}/servicii_online/istoricfacturi?handler=DownloadFactura&id={invoice_id}"
        async with self._session.get(url) as response:
            if response.status == 200:
                with open(save_path, "wb") as f:
                    f.write(await response.read())
                return True
        return False