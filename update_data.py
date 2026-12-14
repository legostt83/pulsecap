#!/usr/bin/env python3
"""
PulseCap v4.0 — Moteur multi-sources (Buybacks 13 zones SEC EDGAR/FMP/CVM/AkShare/EODHD + Dividendes + Consensus 3 ans + Quantitatif)
Récupère pour vos 132 valeurs :
  - Cours actuel, plus bas / plus haut 52 semaines, objectif consensus & multiples
  - Taux de change FX en direct vers l'EUR (12 devises)
  - Droites de régression log-linéaire 3 ans & 5 ans avec canaux ±1σ / ±2σ et Z-score
  - Historique de valorisation (PER & P/FCF sur 4-5 exercices + médianes)
  - Suivi des rachats d'actions (Buybacks) et évolution du nombre d'actions diluées
"""

import csv
import io
import json
import math
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import yfinance as yf

OUTPUT_FILE = "market_data.json"
CUSTOM_TICKERS_FILE = "custom_tickers.json"

FX_PAIRS = {
    "USD": "EURUSD=X",
    "CAD": "EURCAD=X",
    "JPY": "EURJPY=X",
    "HKD": "EURHKD=X",
    "GBP": "EURGBP=X",
    "DKK": "EURDKK=X",
    "CHF": "EURCHF=X",
    "SGD": "EURSGD=X",
    "KRW": "EURKRW=X",
    "AUD": "EURAUD=X",
    "AED": "EURAED=X",
    "NOK": "EURNOK=X",
    "SEK": "EURSEK=X",
}

DEFAULT_FX = {
    "EUR": 1.0,
    "USD": 0.92717,
    "CAD": 0.64495,
    "JPY": 0.005756,
    "HKD": 0.11841,
    "GBP": 1.1984,
    "DKK": 0.13405,
    "CHF": 1.07,
    "SGD": 0.692,
    "KRW": 0.00066,
    "AUD": 0.605,
    "AED": 0.2524,
    "NOK": 0.0855,
    "SEK": 0.0875
}

TICKERS = {
  "XAMS:ADYEN": {
    "yahoo": "ADYEN.AS",
    "name": "Adyen",
    "currency": "EUR"
  },
  "XPAR:EL": {
    "yahoo": "EL.PA",
    "name": "EssilorLuxottica",
    "currency": "EUR"
  },
  "XAMS:WKL": {
    "yahoo": "WKL.AS",
    "name": "Wolters Kluwer",
    "currency": "EUR"
  },
  "XAMS:BESI": {
    "yahoo": "BESI.AS",
    "name": "BE Semiconductor",
    "currency": "EUR"
  },
  "XPAR:IDL": {
    "yahoo": "IDL.PA",
    "name": "ID Logistics",
    "currency": "EUR"
  },
  "MTAA:RACE": {
    "yahoo": "RACE.MI",
    "name": "Ferrari",
    "currency": "EUR"
  },
  "XAMS:THEON": {
    "yahoo": "THEON.AS",
    "name": "Theon International",
    "currency": "EUR"
  },
  "XPAR:VU": {
    "yahoo": "VU.PA",
    "name": "VusionGroup",
    "currency": "EUR"
  },
  "XETR:SAP": {
    "yahoo": "SAP.DE",
    "name": "SAP SE",
    "currency": "EUR"
  },
  "XPAR:VIE": {
    "yahoo": "VIE.PA",
    "name": "Veolia Environnement",
    "currency": "EUR"
  },
  "XPAR:ALSTI": {
    "yahoo": "ALSTI.PA",
    "name": "STIF",
    "currency": "EUR"
  },
  "XPAR:TE": {
    "yahoo": "TE.PA",
    "name": "Technip Energies",
    "currency": "EUR"
  },
  "MTAA:PRY": {
    "yahoo": "PRY.MI",
    "name": "Prysmian",
    "currency": "EUR"
  },
  "XPAR:MEDCL": {
    "yahoo": "MEDCL.PA",
    "name": "MedinCell",
    "currency": "EUR"
  },
  "XMAD:ART": {
    "yahoo": "ART.MC",
    "name": "Arteche",
    "currency": "EUR"
  },
  "XCSE:NOVO B": {
    "yahoo": "NOVO-B.CO",
    "name": "Novo Nordisk",
    "currency": "DKK"
  },
  "XPAR:ALHGR": {
    "yahoo": "ALHGR.PA",
    "name": "Hoffmann Green Cement",
    "currency": "EUR"
  },
  "XPAR:ALBLD": {
    "yahoo": "ALBLD.PA",
    "name": "Bilendi",
    "currency": "EUR"
  },
  "XHKG:1913": {
    "yahoo": "1913.HK",
    "name": "Prada",
    "currency": "HKD"
  },
  "XPAR:CS": {
    "yahoo": "CS.PA",
    "name": "AXA",
    "currency": "EUR"
  },
  "XPAR:ALRIB": {
    "yahoo": "ALRIB.PA",
    "name": "Riber",
    "currency": "EUR"
  },
  "XTSE:CSU": {
    "yahoo": "CSU.TO",
    "name": "Constellation Software",
    "currency": "CAD"
  },
  "XNAS:NVDA": {
    "yahoo": "NVDA",
    "name": "Nvidia Corp",
    "currency": "USD"
  },
  "XNAS:MELI": {
    "yahoo": "MELI",
    "name": "MercadoLibre",
    "currency": "USD"
  },
  "XNAS:AVGO": {
    "yahoo": "AVGO",
    "name": "Broadcom",
    "currency": "USD"
  },
  "XNYS:MA": {
    "yahoo": "MA",
    "name": "Mastercard",
    "currency": "USD"
  },
  "XNAS:CEG": {
    "yahoo": "CEG",
    "name": "Constellation Energy",
    "currency": "USD"
  },
  "XTKS:4568": {
    "yahoo": "4568.T",
    "name": "Daiichi Sankyo",
    "currency": "JPY"
  },
  "XTSE:IVN": {
    "yahoo": "IVN.TO",
    "name": "Ivanhoe Mines",
    "currency": "CAD"
  },
  "XHKG:1211": {
    "yahoo": "1211.HK",
    "name": "BYD Company",
    "currency": "HKD"
  },
  "XNYS:CRCL": {
    "yahoo": "CRCL",
    "name": "Circle Internet",
    "currency": "USD"
  },
  "XNYS:UBER": {
    "yahoo": "UBER",
    "name": "Uber Technologies",
    "currency": "USD"
  },
  "XNAS:SRPT": {
    "yahoo": "SRPT",
    "name": "Sarepta Therapeutics",
    "currency": "USD"
  },
  "XHKG:2050": {
    "yahoo": "2050.HK",
    "name": "Zhejiang Sanhua",
    "currency": "HKD"
  },
  "XNAS:CALM": {
    "yahoo": "CALM",
    "name": "Cal-Maine Foods",
    "currency": "USD"
  },
  "XNYS:LEU": {
    "yahoo": "LEU",
    "name": "Centrus Energy",
    "currency": "USD"
  },
  "XNAS:CRSP": {
    "yahoo": "CRSP",
    "name": "CRISPR Therapeutics",
    "currency": "USD"
  },
  "XLON:SRB": {
    "yahoo": "SRB.L",
    "name": "Serabi Gold",
    "currency": "GBP"
  },
  "XTKS:3350": {
    "yahoo": "3350.T",
    "name": "Metaplanet",
    "currency": "JPY"
  },
  "XNAS:AMSC": {
    "yahoo": "AMSC",
    "name": "American Superconductor",
    "currency": "USD"
  },
  "XNAS:META": {
    "yahoo": "META",
    "name": "Meta Platforms",
    "currency": "USD"
  },
  "XNYS:TDG": {
    "yahoo": "TDG",
    "name": "TransDigm Group",
    "currency": "USD"
  },
  "XNAS:AVAV": {
    "yahoo": "AVAV",
    "name": "AeroVironment",
    "currency": "USD"
  },
  "XNAS:PLTR": {
    "yahoo": "PLTR",
    "name": "Palantir Technologies",
    "currency": "USD"
  },
  "XNYS:VRT": {
    "yahoo": "VRT",
    "name": "Vertiv Holdings",
    "currency": "USD"
  },
  "XNAS:RKLB": {
    "yahoo": "RKLB",
    "name": "Rocket Lab",
    "currency": "USD"
  },
  "XNYS:IONQ": {
    "yahoo": "IONQ",
    "name": "IonQ",
    "currency": "USD"
  },
  "XNAS:AREC": {
    "yahoo": "AREC",
    "name": "American Resources",
    "currency": "USD"
  },
  "XAMS:ASML": {
    "yahoo": "ASML.AS",
    "name": "ASML Holding",
    "currency": "EUR"
  },
  "XAMS:ASM": {
    "yahoo": "ASM.AS",
    "name": "ASM International",
    "currency": "EUR"
  },
  "XNAS:CRDO": {
    "yahoo": "CRDO",
    "name": "Credo Technology",
    "currency": "USD"
  },
  "XNYS:COHR": {
    "yahoo": "COHR",
    "name": "Coherent Corp",
    "currency": "USD"
  },
  "XNYS:TSM": {
    "yahoo": "TSM",
    "name": "TSMC (ADR)",
    "currency": "USD"
  },
  "XNYS:NOW": {
    "yahoo": "NOW",
    "name": "ServiceNow",
    "currency": "USD"
  },
  "XNAS:BKNG": {
    "yahoo": "BKNG",
    "name": "Booking Holdings",
    "currency": "USD"
  },
  "XNYS:ETN": {
    "yahoo": "ETN",
    "name": "Eaton Corp",
    "currency": "USD"
  },
  "XETR:RHM": {
    "yahoo": "RHM.DE",
    "name": "Rheinmetall",
    "currency": "EUR"
  },
  "XETR:ENR": {
    "yahoo": "ENR.DE",
    "name": "Siemens Energy",
    "currency": "EUR"
  },
  "XNYS:GEV": {
    "yahoo": "GEV",
    "name": "GE Vernova",
    "currency": "USD"
  },
  "XNYS:FNV": {
    "yahoo": "FNV",
    "name": "Franco-Nevada",
    "currency": "USD"
  },
  "XNYS:AEM": {
    "yahoo": "AEM",
    "name": "Agnico Eagle Mines",
    "currency": "USD"
  },
  "XNYS:TPL": {
    "yahoo": "TPL",
    "name": "Texas Pacific Land",
    "currency": "USD"
  },
  "XNYS:CCJ": {
    "yahoo": "CCJ",
    "name": "Cameco Corp",
    "currency": "USD"
  },
  "XNAS:AMZN": {
    "yahoo": "AMZN",
    "name": "Amazon.com",
    "currency": "USD"
  },
  "XNYS:SPGI": {
    "yahoo": "SPGI",
    "name": "S&P Global",
    "currency": "USD"
  },
  "XNYS:MCO": {
    "yahoo": "MCO",
    "name": "Moody's Corp",
    "currency": "USD"
  },
  "XNYS:MSCI": {
    "yahoo": "MSCI",
    "name": "MSCI Inc",
    "currency": "USD"
  },
  "XNAS:IBKR": {
    "yahoo": "IBKR",
    "name": "Interactive Brokers",
    "currency": "USD"
  },
  "XPAR:SAF": {
    "yahoo": "SAF.PA",
    "name": "Safran",
    "currency": "EUR"
  },
  "XPAR:EXENS": {
    "yahoo": "EXENS.PA",
    "name": "Exosens",
    "currency": "EUR"
  },
  "XNYS:HWM": {
    "yahoo": "HWM",
    "name": "Howmet Aerospace",
    "currency": "USD"
  },
  "XNAS:CRWD": {
    "yahoo": "CRWD",
    "name": "CrowdStrike",
    "currency": "USD"
  },
  "XNAS:FTNT": {
    "yahoo": "FTNT",
    "name": "Fortinet",
    "currency": "USD"
  },
  "XNAS:PANW": {
    "yahoo": "PANW",
    "name": "Palo Alto Networks",
    "currency": "USD"
  },
  "XBRU:ARGX": {
    "yahoo": "ARGX.BR",
    "name": "argenx SE",
    "currency": "EUR"
  },
  "XETR:MUV2": {
    "yahoo": "MUV2.DE",
    "name": "Munich Re",
    "currency": "EUR"
  },
  "XNYS:ONON": {
    "yahoo": "ONON",
    "name": "On Holding",
    "currency": "USD"
  },
  "XNYS:DECK": {
    "yahoo": "DECK",
    "name": "Deckers Outdoor",
    "currency": "USD"
  },
  "XNAS:MU": {
    "yahoo": "MU",
    "name": "Micron Technology",
    "currency": "USD"
  },
  "XKRX:000660": {
    "yahoo": "000660.KS",
    "name": "SK Hynix",
    "currency": "KRW"
  },
  "XTKS:6857": {
    "yahoo": "6857.T",
    "name": "Advantest",
    "currency": "JPY"
  },
  "XNAS:TER": {
    "yahoo": "TER",
    "name": "Teradyne",
    "currency": "USD"
  },
  "XNYS:KEYS": {
    "yahoo": "KEYS",
    "name": "Keysight Technologies",
    "currency": "USD"
  },
  "XNAS:NXPI": {
    "yahoo": "NXPI",
    "name": "NXP Semiconductors",
    "currency": "USD"
  },
  "XSWX:VACN": {
    "yahoo": "VACN.SW",
    "name": "VAT Group",
    "currency": "CHF"
  },
  "XETR:SMHN": {
    "yahoo": "SMHN.DE",
    "name": "SUSS MicroTec",
    "currency": "EUR"
  },
  "MTAA:TPRO": {
    "yahoo": "TPRO.MI",
    "name": "Technoprobe",
    "currency": "EUR"
  },
  "XNYS:JPM": {
    "yahoo": "JPM",
    "name": "JPMorgan Chase",
    "currency": "USD"
  },
  "XNYS:BAC": {
    "yahoo": "BAC",
    "name": "Bank of America",
    "currency": "USD"
  },
  "XNYS:NU": {
    "yahoo": "NU",
    "name": "Nu Holdings",
    "currency": "USD"
  },
  "XNAS:GRAB": {
    "yahoo": "GRAB",
    "name": "Grab Holdings",
    "currency": "USD"
  },
  "XSES:D05": {
    "yahoo": "D05.SI",
    "name": "DBS Group",
    "currency": "SGD"
  },
  "XATH:TPEIR": {
    "yahoo": "TPEIR.AT",
    "name": "Piraeus Financial",
    "currency": "EUR"
  },
  "XPAR:SCR": {
    "yahoo": "SCR.PA",
    "name": "SCOR SE",
    "currency": "EUR"
  },
  "XHKG:1299": {
    "yahoo": "1299.HK",
    "name": "AIA Group",
    "currency": "HKD"
  },
  "XNYS:RTX": {
    "yahoo": "RTX",
    "name": "RTX Corp",
    "currency": "USD"
  },
  "XLON:BA": {
    "yahoo": "BA.L",
    "name": "BAE Systems",
    "currency": "GBP"
  },
  "XMAD:IDR": {
    "yahoo": "IDR.MC",
    "name": "Indra Sistemas",
    "currency": "EUR"
  },
  "MTAA:FCT": {
    "yahoo": "FCT.MI",
    "name": "Fincantieri",
    "currency": "EUR"
  },
  "XSES:BS6": {
    "yahoo": "BS6.SI",
    "name": "Yangzijiang Shipbuilding",
    "currency": "SGD"
  },
  "PRIVÉ:SPACEX": {
    "yahoo": None,
    "name": "SpaceX (Non coté)",
    "currency": "USD"
  },
  "XNYS:MTZ": {
    "yahoo": "MTZ",
    "name": "MasTec",
    "currency": "USD"
  },
  "XNYS:BE": {
    "yahoo": "BE",
    "name": "Bloom Energy",
    "currency": "USD"
  },
  "XPAR:ALESE": {
    "yahoo": "ALESE.PA",
    "name": "Entech",
    "currency": "EUR"
  },
  "XASX:TEA": {
    "yahoo": "TEA.AX",
    "name": "Tasmea Limited",
    "currency": "AUD"
  },
  "XNYS:OR": {
    "yahoo": "OR",
    "name": "OR Royalties (Osisko)",
    "currency": "USD"
  },
  "XNYS:CDE": {
    "yahoo": "CDE",
    "name": "Coeur Mining",
    "currency": "USD"
  },
  "XAMS:AMG": {
    "yahoo": "AMG.AS",
    "name": "AMG Critical Materials",
    "currency": "EUR"
  },
  "XLON:ATYM": {
    "yahoo": "ATYM.L",
    "name": "Atalaya Mining",
    "currency": "GBP"
  },
  "XPAR:BN": {
    "yahoo": "BN.PA",
    "name": "Danone",
    "currency": "EUR"
  },
  "XAMS:AD": {
    "yahoo": "AD.AS",
    "name": "Ahold Delhaize",
    "currency": "EUR"
  },
  "XNAS:TXRH": {
    "yahoo": "TXRH",
    "name": "Texas Roadhouse",
    "currency": "USD"
  },
  "XHKG:2020": {
    "yahoo": "2020.HK",
    "name": "ANTA Sports",
    "currency": "HKD"
  },
  "XHKG:8371": {
    "yahoo": "8371.HK",
    "name": "Taste Gourmet Group",
    "currency": "HKD"
  },
  "XMAD:PUIG": {
    "yahoo": "PUIG.MC",
    "name": "Puig Brands",
    "currency": "EUR"
  },
  "XNAS:TCOM": {
    "yahoo": "TCOM",
    "name": "Trip.com Group",
    "currency": "USD"
  },
  "XNYS:YUMC": {
    "yahoo": "YUMC",
    "name": "Yum China",
    "currency": "USD"
  },
  "XHKG:0300": {
    "yahoo": "0300.HK",
    "name": "Midea Group",
    "currency": "HKD"
  },
  "XTKS:9983": {
    "yahoo": "9983.T",
    "name": "Fast Retailing (Uniqlo)",
    "currency": "JPY"
  },
  "XATH:BELA": {
    "yahoo": "BELA.AT",
    "name": "Jumbo S.A.",
    "currency": "EUR"
  },
  "XNAS:ONC": {
    "yahoo": "ONC",
    "name": "BeOne Medicines (ex-BeiGene)",
    "currency": "USD"
  },
  "XNAS:BEAM": {
    "yahoo": "BEAM",
    "name": "Beam Therapeutics",
    "currency": "USD"
  },
  "XMAD:CBAV": {
    "yahoo": "CBAV.MC",
    "name": "Clínica Baviera",
    "currency": "EUR"
  },
  "XPAR:IPN": {
    "yahoo": "IPN.PA",
    "name": "Ipsen",
    "currency": "EUR"
  },
  "XCSE:NSIS B": {
    "yahoo": "NSIS-B.CO",
    "name": "Novonesis",
    "currency": "DKK"
  },
  "XHKG:1801": {
    "yahoo": "1801.HK",
    "name": "Innovent Biologics",
    "currency": "HKD"
  },
  "XKOS:049960": {
    "yahoo": "049960.KQ",
    "name": "Cell Biotech",
    "currency": "KRW"
  },
  "XPAR:ATEME": {
    "yahoo": "ATEME.PA",
    "name": "Ateme",
    "currency": "EUR"
  },
  "XPAR:ALLIX": {
    "yahoo": "ALLIX.PA",
    "name": "Wallix Group",
    "currency": "EUR"
  },
  "XTKS:6200": {
    "yahoo": "6200.T",
    "name": "Insource Co",
    "currency": "JPY"
  },
  "XNYS:VICI": {
    "yahoo": "VICI",
    "name": "VICI Properties",
    "currency": "USD"
  },
  "XDFM:EMAAR": {
    "yahoo": "EMAAR.AE",
    "name": "Emaar Properties",
    "currency": "AED"
  }
}


def safe_float(val, default=None):
    try:
        if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
            return default
        return float(val)
    except Exception:
        return default


def fetch_fx_rates(existing_fx):
    fx = dict(DEFAULT_FX)
    if existing_fx:
        fx.update(existing_fx)
    fx["EUR"] = 1.0
    for code, ysym in FX_PAIRS.items():
        try:
            hist = yf.Ticker(ysym).history(period="5d")
            if hist is not None and not hist.empty:
                rate = safe_float(hist["Close"].dropna().iloc[-1])
                if rate and rate > 0:
                    # EURXXX=X donne combien de XXX pour 1 EUR -> on stocke 1 XXX en EUR
                    fx[code] = round(1.0 / rate, 6)
        except Exception as e:
            print(f"[FX] Erreur {code} ({ysym}): {e}")
    return fx


def clean_price_series(series, max_years=25):
    """Nettoie une série de cours ajustés (NaN, <=0, pics aberrants isolés) et limite à max_years."""
    if series is None or series.empty:
        return pd.Series(dtype=float)

    s = pd.to_numeric(series, errors="coerce").dropna()
    s = s[np.isfinite(s.values) & (s > 0)]
    if s.empty:
        return pd.Series(dtype=float)

    # Normalisation de l'index temporel (trié, sans doublons)
    if s.index.tz is not None:
        s.index = s.index.tz_localize(None)
    s = s[~s.index.duplicated(keep="last")].sort_index()

    # Limite de profondeur (ex. 20 ans max)
    if max_years and len(s) > 10:
        cutoff = s.index[-1] - pd.DateOffset(years=max_years)
        s = s[s.index >= cutoff]

    # Suppression des artefacts/pics aberrants isolés (ex. bascule ponctuelle GBp/GBP ou mauvais tick)
    if len(s) >= 5:
        vals = s.values.astype(float)
        keep = np.ones(len(vals), dtype=bool)
        for i in range(1, len(vals) - 1):
            prev_v, cur_v, next_v = vals[i - 1], vals[i], vals[i + 1]
            if prev_v > 0 and next_v > 0 and cur_v > 0:
                neighbors_ratio = max(prev_v / next_v, next_v / prev_v)
                jump_prev = max(cur_v / prev_v, prev_v / cur_v)
                jump_next = max(cur_v / next_v, next_v / cur_v)
                if neighbors_ratio < 1.6 and jump_prev > 2.8 and jump_next > 2.8:
                    keep[i] = False
        s = s.iloc[keep]

    return s


def compute_log_regression(close_series, years=5, proj_years=1):
    """
    Calcule la régression log-linéaire façon Hiboo sur ln(Prix) en temps réel (années) :
      - CAGR théorique déduit de la pente
      - R² (fiabilité de la tendance)
      - Écart-type σ des résidus logarithmiques
      - Écart actuel en % et en multiple de σ (Z-score)
      - Prix théorique actuel (Centrale) et projection à +2 ans
    """
    s = clean_price_series(close_series, max_years=None)
    if len(s) < 10:
        return None

    if years is not None:
        start_dt = s.index[-1] - pd.DateOffset(years=years)
        s = s[s.index >= start_dt]
        if len(s) < 10:
            return None

    prices = s.values.astype(float)
    t_years = np.array([(d - s.index[0]).days / 365.25 for d in s.index], dtype=float)
    if t_years[-1] < 0.25:
        return None

    y = np.log(prices)
    slope, intercept = np.polyfit(t_years, y, 1)
    y_hat = slope * t_years + intercept
    residuals = y - y_hat
    sigma = float(np.std(residuals, ddof=1)) if len(residuals) > 2 else float(np.std(residuals))

    ss_res = float(np.sum(residuals ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = max(0.0, min(1.0, 1.0 - (ss_res / ss_tot))) if ss_tot > 0 else 0.0

    cagr = math.exp(slope) - 1.0
    center_now = math.exp(float(y_hat[-1]))
    dev_pct = (float(prices[-1]) - center_now) / center_now if center_now > 0 else 0.0
    z_score = float(residuals[-1] / sigma) if sigma > 1e-9 else 0.0
    proj_1y = math.exp(float(intercept + slope * (t_years[-1] + 1.0)))
    proj_2y = math.exp(float(intercept + slope * (t_years[-1] + 2.0)))

    return {
        "start_date": s.index[0].strftime("%Y-%m-%d"),
        "end_date": s.index[-1].strftime("%Y-%m-%d"),
        "z_score": round(z_score, 2),
        "dev_pct": round(dev_pct, 4),
        "cagr": round(cagr, 4),
        "r2": round(r2, 3),
        "sigma": round(sigma, 4),
        "center_now": round(center_now, 2),
        "proj_1y": round(proj_1y, 2),
        "proj_2y": round(proj_2y, 2),
        "up1_now": round(math.exp(float(y_hat[-1]) + sigma), 2),
        "up2_now": round(math.exp(float(y_hat[-1]) + 2 * sigma), 2),
        "dn1_now": round(math.exp(float(y_hat[-1]) - sigma), 2),
        "dn2_now": round(math.exp(float(y_hat[-1]) - 2 * sigma), 2),
    }


def find_row(df, candidates):
    """Trouve la première ligne existante parmi une liste de noms dans un DataFrame yfinance."""
    if df is None or df.empty:
        return None
    idx_map = {str(k).strip().lower(): k for k in df.index}
    for cand in candidates:
        if cand.lower() in idx_map:
            return df.loc[idx_map[cand.lower()]]
    return None


def compute_valuation_and_buybacks(tk, hist_close, info, is_pence):
    """Extrait l'historique PER / P-FCF, buybacks, données Prix Juste et historique Quantitatif annuel (6 indicateurs)."""
    val_years, pe_vals, pfcf_vals = [], [], []
    bb_years, shares_m, buyback_m = [], [], []
    fv_years, fv_eps, fv_fcf_ps, fv_prices = [], [], [], []
    q_years, q_rev_m, q_ni_m, q_fcf_m, q_fcf_margin, q_roic, q_nd_ebitda = [], [], [], [], [], [], []
    scale = 0.01 if is_pence else 1.0

    try:
        fin = tk.financials
        cf = tk.cashflow
        bs = tk.balance_sheet
    except Exception:
        fin, cf, bs = None, None, None

    # Income statement rows
    rev_row = find_row(fin, ["Total Revenue", "Operating Revenue", "Revenue"])
    eps_row = find_row(fin, ["Diluted EPS", "Basic EPS"])
    shares_row = find_row(fin, ["Diluted Average Shares", "Basic Average Shares"])
    net_inc_row = find_row(fin, ["Net Income", "Net Income Common Stockholders", "Net Income Continuous Operations"])
    ebit_row = find_row(fin, ["EBIT", "Operating Income", "Total Operating Income As Reported"])
    ebitda_row = find_row(fin, ["EBITDA", "Normalized EBITDA"])
    pretax_row = find_row(fin, ["Pretax Income"])
    tax_row = find_row(fin, ["Tax Provision"])
    da_row = find_row(fin, ["Reconciled Depreciation", "Depreciation And Amortization In Income Statement"])

    # Cash flow rows
    fcf_row = find_row(cf, ["Free Cash Flow"])
    ocf_row = find_row(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
    capex_row = find_row(cf, ["Capital Expenditure"])
    da_cf_row = find_row(cf, ["Depreciation And Amortization", "Depreciation Amortization Depletion"])
    repurchase_row = find_row(cf, [
        "Repurchase Of Capital Stock",
        "Common Stock Payments",
        "Repurchase Of Common Stock",
        "Purchase Of Treasury Stock",
        "Payments For Repurchase Of Common Stock",
        "Treasury Stock",
        "Net Common Stock Issuance",
    ])

    # Balance sheet rows
    inv_cap_row = find_row(bs, ["Invested Capital"])
    net_debt_row = find_row(bs, ["Net Debt"])
    tot_debt_row = find_row(bs, ["Total Debt", "Long Term Debt And Capital Lease Obligation", "Long Term Debt"])
    cash_row = find_row(bs, [
        "Cash Cash Equivalents And Short Term Investments",
        "Cash And Cash Equivalents",
        "Cash Financial",
    ])
    equity_row = find_row(bs, [
        "Stockholders Equity",
        "Total Equity Gross Minority Interest",
        "Common Stock Equity",
    ])

    def get_col_val(row, col):
        if row is None:
            return None
        if col in row.index:
            return safe_float(row.get(col))
        # Match by year if balance sheet / cashflow column timestamps differ slightly
        if hasattr(col, "year"):
            for idx_c in row.index:
                if hasattr(idx_c, "year") and idx_c.year == col.year:
                    return safe_float(row.get(idx_c))
        return None

    cols = []
    if fin is not None and not fin.empty:
        cols = sorted(list(fin.columns))
    elif cf is not None and not cf.empty:
        cols = sorted(list(cf.columns))

    for col in cols:
        yr_label = str(col.year) if hasattr(col, "year") else str(col)[:4]
        fy_label = f"FY{yr_label[-2:]}" if len(yr_label) == 4 and yr_label.isdigit() else yr_label

        yr_price = None
        if hist_close is not None and not hist_close.empty and hasattr(col, "year"):
            try:
                target_ts = pd.Timestamp(col).tz_localize(None)
                idx_naive = hist_close.index.tz_localize(None) if hist_close.index.tz is not None else hist_close.index
                mask = idx_naive <= target_ts + pd.Timedelta(days=10)
                if mask.any():
                    yr_price = safe_float(hist_close.iloc[np.where(mask)[0][-1]])
            except Exception:
                pass

        rev = get_col_val(rev_row, col)
        ni = get_col_val(net_inc_row, col)
        sh = get_col_val(shares_row, col)
        if sh and sh > 0:
            bb_years.append(yr_label)
            shares_m.append(round(sh / 1e6, 2))
            rep = get_col_val(repurchase_row, col) or 0.0
            buyback_m.append(round(abs(rep) / 1e6, 2) if rep else 0.0)

        eps = get_col_val(eps_row, col)
        if eps is None and ni is not None and sh and sh > 0:
            eps = ni / sh

        fcf = get_col_val(fcf_row, col)
        if fcf is None:
            o_v, c_v = get_col_val(ocf_row, col), get_col_val(capex_row, col)
            if o_v is not None and c_v is not None:
                fcf = o_v + c_v if c_v < 0 else o_v - c_v

        # Quantitative annual history (Revenus, Bénéfices, FCF, Marge FCF, ROIC, Dette Nette/EBITDA)
        ebit = get_col_val(ebit_row, col)
        ebitda = get_col_val(ebitda_row, col)
        if ebitda is None and ebit is not None:
            da = get_col_val(da_row, col) or get_col_val(da_cf_row, col)
            if da is not None:
                ebitda = ebit + abs(da)

        # Effective tax rate for NOPAT
        tax_rate = 0.21
        pretax = get_col_val(pretax_row, col)
        tax_prov = get_col_val(tax_row, col)
        if pretax and pretax > 0 and tax_prov is not None:
            tr = tax_prov / pretax
            if 0.0 <= tr <= 0.45:
                tax_rate = tr

        # Invested Capital for ROIC
        tot_debt = get_col_val(tot_debt_row, col)
        cash = get_col_val(cash_row, col)
        equity = get_col_val(equity_row, col)
        inv_cap = get_col_val(inv_cap_row, col)
        if inv_cap is None and equity is not None:
            inv_cap = equity + (tot_debt or 0.0) - (cash or 0.0)

        roic_val = None
        if ebit is not None and inv_cap is not None and inv_cap > 0:
            nopat = ebit * (1.0 - tax_rate)
            r_pct = (nopat / inv_cap) * 100.0
            if -100.0 <= r_pct <= 200.0:
                roic_val = round(r_pct, 1)

        # Net Debt / EBITDA
        net_debt = get_col_val(net_debt_row, col)
        if net_debt is None and (tot_debt is not None or cash is not None):
            net_debt = (tot_debt or 0.0) - (cash or 0.0)

        nd_ebitda_val = None
        if net_debt is not None and ebitda is not None and ebitda > 0:
            ratio = net_debt / ebitda
            if -15.0 <= ratio <= 25.0:
                nd_ebitda_val = round(ratio, 2)

        fcf_margin_val = None
        if fcf is not None and rev is not None and rev > 0:
            fm = (fcf / rev) * 100.0
            if -150.0 <= fm <= 120.0:
                fcf_margin_val = round(fm, 1)

        if any(v is not None for v in (rev, ni, fcf, roic_val, nd_ebitda_val)):
            q_years.append(fy_label)
            q_rev_m.append(round(rev / 1e6, 1) if rev is not None else None)
            q_ni_m.append(round(ni / 1e6, 1) if ni is not None else None)
            q_fcf_m.append(round(fcf / 1e6, 1) if fcf is not None else None)
            q_fcf_margin.append(fcf_margin_val)
            q_roic.append(roic_val)
            q_nd_ebitda.append(nd_ebitda_val)

        fcf_ps = (fcf / sh) if (fcf is not None and sh and sh > 0) else None

        if eps is not None or fcf_ps is not None:
            fv_years.append(yr_label)
            fv_eps.append(round(eps, 2) if eps is not None else None)
            fv_fcf_ps.append(round(fcf_ps, 2) if fcf_ps is not None else None)
            fv_prices.append(round(yr_price, 2) if yr_price is not None else None)

        pe_yr = None
        if yr_price and eps and eps > 0:
            ratio = yr_price / eps
            if 0 < ratio < 200:
                pe_yr = round(ratio, 1)

        pfcf_yr = None
        if yr_price and fcf_ps and fcf_ps > 0:
            ratio = yr_price / fcf_ps
            if 0 < ratio < 200:
                pfcf_yr = round(ratio, 1)

        if pe_yr is not None or pfcf_yr is not None:
            val_years.append(yr_label)
            pe_vals.append(pe_yr)
            pfcf_vals.append(pfcf_yr)

    pe_cur = safe_float(info.get("trailingPE")) or safe_float(info.get("forwardPE"))
    if pe_cur and (pe_cur <= 0 or pe_cur > 250):
        pe_cur = None
    elif pe_cur:
        pe_cur = round(pe_cur, 1)

    mcap = safe_float(info.get("marketCap"))
    fcf_ttm = safe_float(info.get("freeCashflow"))
    pfcf_cur = None
    if mcap and fcf_ttm and fcf_ttm > 0:
        ratio = mcap / fcf_ttm
        if 0 < ratio < 250:
            pfcf_cur = round(ratio, 1)

    if pe_cur is not None or pfcf_cur is not None:
        val_years.append("Actuel")
        pe_vals.append(pe_cur)
        pfcf_vals.append(pfcf_cur)

    valid_pe = [v for v in pe_vals if v is not None]
    valid_pfcf = [v for v in pfcf_vals if v is not None]

    valuation = {
        "years": val_years,
        "pe": pe_vals,
        "pfcf": pfcf_vals,
        "pe_median": round(float(np.median(valid_pe)), 1) if valid_pe else None,
        "pfcf_median": round(float(np.median(valid_pfcf)), 1) if valid_pfcf else None,
        "pe_current": pe_cur,
        "pfcf_current": pfcf_cur,
        "forward_pe": round(safe_float(info.get("forwardPE")), 1) if safe_float(info.get("forwardPE")) else None,
        "ev_ebitda": round(safe_float(info.get("enterpriseToEbitda")), 1) if safe_float(info.get("enterpriseToEbitda")) else None,
    }

    total_change_pct = None
    annual_rate_pct = None
    if len(shares_m) >= 2 and shares_m[0] > 0:
        total_change_pct = round(((shares_m[-1] - shares_m[0]) / shares_m[0]) * 100.0, 2)
        n_yrs = max(len(shares_m) - 1, 1)
        annual_rate_pct = round((((shares_m[-1] / shares_m[0]) ** (1.0 / n_yrs)) - 1.0) * 100.0, 2)

    buybacks = {
        "years": bb_years,
        "shares_m": shares_m,
        "buyback_m": buyback_m,
        "total_change_pct": total_change_pct,
        "annual_rate_pct": annual_rate_pct,
        "last_buyback_m": buyback_m[-1] if buyback_m else None,
    }

    def calc_perf_cagr(arr):
        pos = [(i, v) for i, v in enumerate(arr) if v is not None and v > 0]
        if len(pos) < 2:
            return None, None
        i0, v0 = pos[0]
        i1, v1 = pos[-1]
        n = max(i1 - i0, 1)
        perf = round(((v1 - v0) / v0) * 100.0, 2)
        cagr = round((((v1 / v0) ** (1.0 / n)) - 1.0) * 100.0, 2)
        return perf, cagr

    eps_ttm = safe_float(info.get("trailingEps"))
    if eps_ttm is not None:
        eps_ttm = round(eps_ttm * scale, 2)
    else:
        pos_eps = [v for v in fv_eps if v is not None and v > 0]
        eps_ttm = pos_eps[-1] if pos_eps else None

    shares_out = safe_float(info.get("sharesOutstanding"))
    fcf_ps_ttm = None
    if fcf_ttm is not None and shares_out and shares_out > 0:
        fcf_ps_ttm = round((fcf_ttm / shares_out), 2)
    else:
        pos_fcf = [v for v in fv_fcf_ps if v is not None and v > 0]
        fcf_ps_ttm = pos_fcf[-1] if pos_fcf else None

    eg = safe_float(info.get("earningsGrowth"))
    rg = safe_float(info.get("revenueGrowth"))
    analyst_growth = round((eg if eg is not None else rg) * 100.0, 2) if (eg is not None or rg is not None) else None

    raw_dy = safe_float(info.get("dividendYield"), 0.0) or 0.0
    div_yield_pct = round(raw_dy * 100.0 if raw_dy < 0.25 else raw_dy, 2)

    _, eps_cagr = calc_perf_cagr(fv_eps)
    _, fcf_cagr = calc_perf_cagr(fv_fcf_ps)

    fair_value_data = {
        "years": fv_years,
        "eps": fv_eps,
        "fcf_ps": fv_fcf_ps,
        "prices": fv_prices,
        "eps_ttm": eps_ttm,
        "fcf_ps_ttm": fcf_ps_ttm,
        "eps_cagr": eps_cagr,
        "fcf_cagr": fcf_cagr,
        "analyst_growth": analyst_growth,
        "div_yield": div_yield_pct,
    }

    rev_perf, rev_cagr = calc_perf_cagr(q_rev_m)
    ni_perf, ni_cagr = calc_perf_cagr(q_ni_m)
    fcf_perf, fcf_cagr_q = calc_perf_cagr(q_fcf_m)

    fin_curr = str(info.get("financialCurrency") or info.get("currency") or "").strip()
    if fin_curr in ("GBp", "GBX"):
        fin_curr = "GBP"

    quant = {
        "years": q_years,
        "fin_currency": fin_curr or None,
        "revenue_m": q_rev_m,
        "net_income_m": q_ni_m,
        "fcf_m": q_fcf_m,
        "fcf_margin": q_fcf_margin,
        "roic": q_roic,
        "net_debt_ebitda": q_nd_ebitda,
        "rev_perf": rev_perf,
        "rev_cagr": rev_cagr,
        "ni_perf": ni_perf,
        "ni_cagr": ni_cagr,
        "fcf_perf": fcf_perf,
        "fcf_cagr": fcf_cagr_q,
    }

    return valuation, buybacks, fair_value_data, quant


HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9,fr;q=0.8",
}

STOOQ_MIC_SUFFIX = {
    "XNAS": ".US", "XNYS": ".US",
    "XETR": ".DE",
    "XLON": ".UK",
    "XTKS": ".JP",
    "XHKG": ".HK",
    "XWAR": ".PL",
}


def http_get_text(url, timeout=8):
    req = urllib.request.Request(url, headers=HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_yahoo_v8_dividends(ysym, scale=1.0):
    """Récupère les dividendes directement via Yahoo Chart API v8 (events=div,split) en secours mondial."""
    divs = {}
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ysym)}?range=max&interval=1d&events=div,split"
        data = json.loads(http_get_text(url, timeout=8))
        res = (data.get("chart", {}).get("result") or [None])[0]
        if not res:
            return divs
        ev_divs = (res.get("events") or {}).get("dividends") or {}
        for _, item in ev_divs.items():
            ts = item.get("date")
            amt = safe_float(item.get("amount"))
            if ts and amt and amt > 0:
                dt = pd.Timestamp.fromtimestamp(int(ts), tz="UTC").tz_localize(None).normalize()
                divs[dt] = round(amt * scale, 6)
    except Exception:
        pass
    return divs


def fetch_nasdaq_official_dividends(mic_ticker, ysym, splits_series=None):
    """Récupère l'historique officiel des dividendes US via l'API publique Nasdaq (NASDAQ & NYSE)."""
    divs = {}
    mic = (mic_ticker.split(":")[0] if ":" in mic_ticker else "").upper()
    if mic not in ("XNAS", "XNYS") and "." in ysym:
        return divs
    sym = ysym.split(".")[0].upper()
    try:
        url = f"https://api.nasdaq.com/api/quote/{urllib.parse.quote(sym)}/dividends?assetclass=stocks"
        data = json.loads(http_get_text(url, timeout=8))
        rows = (((data.get("data") or {}).get("dividends") or {}).get("rows")) or []
        for row in rows:
            ex_str = str(row.get("exOrEffDate") or "").strip()
            amt_str = str(row.get("amount") or "").replace("$", "").replace(",", "").strip()
            amt = safe_float(amt_str)
            if not ex_str or ex_str.upper() == "N/A" or not amt or amt <= 0:
                continue
            try:
                dt = pd.to_datetime(ex_str, format="%m/%d/%Y", errors="coerce")
                if pd.isna(dt):
                    dt = pd.to_datetime(ex_str, errors="coerce")
                if pd.isna(dt):
                    continue
                dt = dt.tz_localize(None).normalize() if dt.tzinfo is not None else dt.normalize()
                if splits_series is not None and not splits_series.empty:
                    future_splits = splits_series[splits_series.index > dt]
                    if not future_splits.empty:
                        factor = float(np.prod(future_splits.values))
                        if factor > 1.01 or factor < 0.99:
                            amt = amt / factor
                divs[dt] = round(amt, 6)
            except Exception:
                continue
    except Exception:
        pass
    return divs


def fetch_stooq_adj_series(mic_ticker, ysym):
    """Source de secours gratuite Stooq (cours ajustés dividendes/splits pour US, DE, UK, JP, HK, PL)."""
    mic = (mic_ticker.split(":")[0] if ":" in mic_ticker else "").upper()
    suf = STOOQ_MIC_SUFFIX.get(mic)
    if not suf:
        return pd.Series(dtype=float)
    base = ysym.split(".")[0].upper().replace("-", ".")
    stooq_sym = f"{base}{suf}"
    try:
        url = f"https://stooq.com/q/d/l/?s={urllib.parse.quote(stooq_sym)}&i=d"
        text = http_get_text(url, timeout=8)
        if not text or "No data" in text or "Date,Open" not in text[:80]:
            return pd.Series(dtype=float)
        df = pd.read_csv(io.StringIO(text))
        if df.empty or "Date" not in df.columns or "Close" not in df.columns:
            return pd.Series(dtype=float)
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
        df = df.dropna(subset=["Date", "Close"]).set_index("Date").sort_index()
        return pd.to_numeric(df["Close"], errors="coerce").dropna()
    except Exception:
        return pd.Series(dtype=float)


def merge_dividend_dicts(primary_divs, extra_divs):
    """Fusionne deux dictionnaires {ex_date: montant} en dédupliquant les dates proches (±5 jours)."""
    merged = dict(primary_divs)
    existing_dates = sorted(merged.keys())
    for dt, amt in sorted(extra_divs.items()):
        if amt <= 0:
            continue
        is_dup = any(abs((dt - ed).days) <= 5 for ed in existing_dates)
        if not is_dup:
            merged[dt] = amt
            existing_dates.append(dt)
    return dict(sorted(merged.items()))


def reconstruct_total_return_series(raw_daily, yf_adj_daily, div_dict):
    """
    Reconstruit la série exacte 'Avec dividendes réinvestis' (Total Return) alignée sur raw_daily :
      - Aujourd'hui : adj[-1] == raw[-1]
      - À chaque date ex-dividende t : tous les cours antérieurs sont multipliés par (P_{t-1} - D_t) / P_{t-1}
      - Croise avec Yahoo Adj Close quotidien pour retenir la série la plus complète sur 25 ans.
    """
    if raw_daily is None or raw_daily.empty:
        return raw_daily, 0, 0.0

    idx = raw_daily.index
    raw_vals = raw_daily.values.astype(float)
    n = len(raw_vals)
    factors = np.ones(n, dtype=float)
    valid_div_count = 0
    valid_div_total = 0.0

    if div_dict:
        start_dt = idx[0]
        end_dt = idx[-1]
        for ex_dt, amt in sorted(div_dict.items()):
            if ex_dt < start_dt or ex_dt > end_dt or amt <= 0:
                continue
            pos = int(idx.searchsorted(ex_dt))
            if pos <= 0 or pos >= n:
                continue
            p_prev = raw_vals[pos - 1]
            if p_prev <= 0 or amt >= 0.35 * p_prev:
                continue
            ratio = (p_prev - amt) / p_prev
            if 0.65 <= ratio < 1.0:
                factors[:pos] *= ratio
                valid_div_count += 1
                valid_div_total += float(amt)

    calc_adj = pd.Series(raw_vals * factors, index=idx)

    if yf_adj_daily is not None and not yf_adj_daily.empty:
        yf_aligned = yf_adj_daily.reindex(idx, method="nearest", tolerance=pd.Timedelta(days=3)).dropna()
        if len(yf_aligned) == n and yf_aligned.iloc[-1] > 0:
            yf_norm = yf_aligned * (raw_vals[-1] / float(yf_aligned.iloc[-1]))
            calc_ratio = float(calc_adj.iloc[0] / raw_vals[0]) if raw_vals[0] > 0 else 1.0
            yf_ratio = float(yf_norm.iloc[0] / raw_vals[0]) if raw_vals[0] > 0 else 1.0
            if 0.05 < yf_ratio < calc_ratio - 0.005 and yf_ratio < 0.995:
                return yf_norm, max(valid_div_count, 1), round(valid_div_total, 2)

    return calc_adj, valid_div_count, round(valid_div_total, 2)


def compute_dividend_history(div_dict, raw_daily, price, info, div_sources, scale=1.0, eps_ttm=None):
    """
    Agrège l'historique officiel multi-sources des dividendes par année civile (jusqu'à 12 ans)
    pour alimenter le diagramme 'Buybacks & Dividendes' :
      - Dividende annuel par action (DPS)
      - Rendement annuel (%) calculé sur le cours de clôture fin d'année
      - Dividende TTM (12 mois glissants), rendement actuel, CAGR 5 ans, payout ratio, série d'années consécutives
    """
    now_utc = datetime.now(timezone.utc)
    cur_year = now_utc.year
    cur_month = now_utc.month

    annual_sums = {}
    ttm_dps = 0.0
    last_ex_date = None
    last_amount = None
    cutoff_ttm = pd.Timestamp(now_utc.replace(tzinfo=None)) - pd.Timedelta(days=365)

    if div_dict:
        for dt, amt in sorted(div_dict.items()):
            if amt is None or amt <= 0:
                continue
            yr = int(dt.year)
            annual_sums[yr] = annual_sums.get(yr, 0.0) + float(amt)
            if dt >= cutoff_ttm:
                ttm_dps += float(amt)
            last_ex_date = dt.strftime("%Y-%m-%d")
            last_amount = round(float(amt), 4)

    # Repli TTM via info.dividendRate si l'entreprise verse mais que le calendrier 365j tombe entre 2 détachements
    info_rate = safe_float(info.get("dividendRate"))
    if info_rate and info_rate > 0:
        info_rate = info_rate * scale
    if ttm_dps <= 0 and info_rate and info_rate > 0:
        ttm_dps = info_rate

    # Sélection des 12 dernières années civiles pertinentes
    sorted_yrs = sorted(annual_sums.keys())
    if len(sorted_yrs) > 12:
        sorted_yrs = sorted_yrs[-12:]

    years_out = []
    dps_out = []
    yield_out = []

    for yr in sorted_yrs:
        dps_v = round(annual_sums[yr], 3)
        # Détecte si l'année en cours est encore incomplète
        is_partial = (yr == cur_year and cur_month < 11 and (yr - 1) in annual_sums and dps_v < 0.80 * annual_sums[yr - 1])
        yr_lbl = f"{yr}*" if is_partial else str(yr)
        years_out.append(yr_lbl)
        dps_out.append(dps_v)

        # Cours de clôture de fin d'année pour calculer le rendement annuel historique
        yr_yield = None
        if raw_daily is not None and not raw_daily.empty:
            yr_slice = raw_daily[raw_daily.index.year == yr]
            if not yr_slice.empty:
                yr_close = float(yr_slice.iloc[-1])
                if yr_close > 0:
                    y_pct = (dps_v / yr_close) * 100.0
                    if 0.0 <= y_pct <= 30.0:
                        yr_yield = round(y_pct, 2)
        yield_out.append(yr_yield)

    # Rendement actuel (%)
    cur_yield = None
    if price and price > 0 and ttm_dps > 0:
        y_calc = (ttm_dps / price) * 100.0
        if 0.0 < y_calc <= 30.0:
            cur_yield = round(y_calc, 2)
    if cur_yield is None:
        raw_dy = safe_float(info.get("dividendYield"), 0.0) or 0.0
        if raw_dy > 0:
            dy_pct = raw_dy * 100.0 if raw_dy < 0.25 else raw_dy
            if 0.0 < dy_pct <= 30.0:
                cur_yield = round(dy_pct, 2)

    # Croissance annuelle moyenne (CAGR 5 ans ou max disponible) sur années complètes
    full_yrs = [yr for yr in sorted_yrs if not (yr == cur_year and cur_month < 11 and (yr - 1) in annual_sums and annual_sums[yr] < 0.80 * annual_sums[yr - 1])]
    cagr_5y = None
    if len(full_yrs) >= 2:
        end_yr = full_yrs[-1]
        # Cherche un point de départ ~5 ans avant (ou le plus ancien disponible)
        target_start = end_yr - 5
        start_yr = min(full_yrs, key=lambda y: abs(y - target_start))
        if start_yr >= end_yr:
            start_yr = full_yrs[0]
        span = end_yr - start_yr
        v0 = annual_sums.get(start_yr, 0.0)
        v1 = annual_sums.get(end_yr, 0.0)
        if span >= 1 and v0 > 0 and v1 > 0:
            cagr_val = (((v1 / v0) ** (1.0 / span)) - 1.0) * 100.0
            if -80.0 <= cagr_val <= 150.0:
                cagr_5y = round(cagr_val, 1)

    # Nombre d'années consécutives de versement sans interruption (en partant de la dernière année complète)
    streak = 0
    if full_yrs:
        check_yr = full_yrs[-1]
        if check_yr >= cur_year - 1:
            while annual_sums.get(check_yr, 0.0) > 0:
                streak += 1
                check_yr -= 1

    # Payout ratio (%)
    payout_pct = None
    pr_raw = safe_float(info.get("payoutRatio"))
    if pr_raw is not None and 0.0 <= pr_raw <= 2.5:
        payout_pct = round(pr_raw * 100.0, 1)
    elif ttm_dps > 0 and eps_ttm and eps_ttm > 0:
        pr_calc = (ttm_dps / eps_ttm) * 100.0
        if 0.0 <= pr_calc <= 250.0:
            payout_pct = round(pr_calc, 1)

    return {
        "years": years_out,
        "annual_dps": dps_out,
        "annual_yield_pct": yield_out,
        "ttm_dps": round(ttm_dps, 3) if ttm_dps > 0 else 0.0,
        "current_yield_pct": cur_yield if cur_yield is not None else 0.0,
        "cagr_5y_pct": cagr_5y,
        "payout_ratio_pct": payout_pct,
        "streak_years": int(streak),
        "last_ex_date": last_ex_date,
        "last_amount": last_amount,
        "sources": list(div_sources or []),
        "has_dividends": bool(len(dps_out) > 0 or (cur_yield and cur_yield > 0)),
    }


# ============================================================================
# MOTEUR MULTI-ZONES BUYBACKS (13 ZONES GRATUITES : SEC EDGAR, FMP, CVM, AKSHARE, EODHD, RÉGULATEURS)
# ============================================================================
SEC_HEADERS = {
    "User-Agent": os.environ.get("SEC_USER_AGENT", "PulseCap/4.0 (pulsecap-bot@users.noreply.github.com)"),
    "Accept-Encoding": "gzip, deflate",
    "Accept": "application/json",
}
_SEC_CIK_CACHE = None
_API_QUOTA = {"fmp": 0, "eodhd": 0}


def classify_buyback_zone(mic_ticker, ysym, name=""):
    """Classe chaque valeur dans l'une des 13 zones gratuites Buybacks avec liens officiels & particularités."""
    y = (ysym or "").strip().upper()
    mic = (mic_ticker or "").split(":")[0].strip().upper()
    code_raw = y.split(".")[0] if y else (mic_ticker or "").split(":")[-1].strip().upper()
    q_name = urllib.parse.quote(name or code_raw)
    q_sym = urllib.parse.quote(y or code_raw)
    yf_cf_url = f"https://finance.yahoo.com/quote/{q_sym}/cash-flow/" if y else ""

    # 1. États-Unis (US)
    if mic in ("XNAS", "XNYS") or ("." not in y and y != ""):
        return {
            "zone_code": "US",
            "zone": "États-Unis (US)",
            "flag": "🇺🇸",
            "primary_source": "SEC EDGAR API (XBRL)",
            "reliability": "Excellente",
            "note": "Données XBRL officielles SEC EDGAR (montant exact des rachats + budget restant autorisé si publié).",
            "links": [
                {"label": "SEC EDGAR (10-K/10-Q)", "url": f"https://www.sec.gov/edgar/search/#/q={urllib.parse.quote(code_raw)}"},
                {"label": "Yahoo Cash Flow", "url": yf_cf_url},
            ],
        }

    # 2. Canada (.TO)
    if y.endswith(".TO") or mic == "XTSE":
        return {
            "zone_code": "CA",
            "zone": "Canada (CA)",
            "flag": "🇨🇦",
            "primary_source": "Yahoo Finance + SEDAR+",
            "reliability": "Bonne",
            "note": "Normes comptables proches des US (programmes NCIB publiés sur SEDAR+).",
            "links": [
                {"label": "SEDAR+ (Dépôts)", "url": "https://www.sedarplus.ca/landingpage/"},
                {"label": "Yahoo Cash Flow", "url": yf_cf_url},
            ],
        }

    # 3. Australie (.AX)
    if y.endswith(".AX") or mic == "XASX":
        return {
            "zone_code": "AU",
            "zone": "Australie (AU)",
            "flag": "🇦🇺",
            "primary_source": "Yahoo Finance (Annuel) + ASX",
            "reliability": "Bonne",
            "note": "Publication semestrielle (juin/décembre) : flux annuel (.cashflow) privilégié sur yfinance pour éviter les tableaux trimestriels vides.",
            "links": [
                {"label": f"ASX ({code_raw})", "url": f"https://www.asx.com.au/markets/company/{urllib.parse.quote(code_raw)}"},
                {"label": "Yahoo Cash Flow", "url": yf_cf_url},
            ],
        }

    # 4. Suisse (.SW)
    if y.endswith(".SW") or mic == "XSWX":
        return {
            "zone_code": "CH",
            "zone": "Suisse (CH)",
            "flag": "🇨🇭",
            "primary_source": "Yahoo Finance (Annuel) + SIX",
            "reliability": "Bonne (SMI)",
            "note": "Annulations souvent via « seconde ligne de négoce » SIX : rachats visibles sur le Cash Flow annuel/semestriel (Repurchase Of Capital Stock).",
            "links": [
                {"label": "SIX Swiss (2e ligne)", "url": "https://www.six-group.com/en/products-services/the-swiss-stock-exchange/market-data/shares/share-buybacks.html"},
                {"label": "Yahoo Cash Flow", "url": yf_cf_url},
            ],
        }

    # 5. France (.PA)
    if y.endswith(".PA") or mic == "XPAR":
        return {
            "zone_code": "FR",
            "zone": "France (FR)",
            "flag": "🇫🇷",
            "primary_source": "Yahoo Finance + Info-Financière (AMF)",
            "reliability": "Moyenne",
            "note": "Déclarations hebdomadaires de rachats d'actions propres disponibles sur Info-Financière (AMF) et data.gouv.fr.",
            "links": [
                {"label": "AMF Info-Financière", "url": "https://www.info-financiere.fr/"},
                {"label": "data.gouv.fr (AMF)", "url": f"https://www.data.gouv.fr/fr/datasets/?q={urllib.parse.quote('info-financiere AMF')}"},
                {"label": "Yahoo Cash Flow", "url": yf_cf_url},
            ],
        }

    # 6. Royaume-Uni (.L)
    if y.endswith(".L") or mic == "XLON":
        return {
            "zone_code": "GB",
            "zone": "Royaume-Uni (GB)",
            "flag": "🇬🇧",
            "primary_source": "Companies House + Yahoo Finance",
            "reliability": "Bonne",
            "note": "Annonces « Transaction in Own Shares » (RNS) et formulaires SH03 très réguliers sur Companies House.",
            "links": [
                {"label": "Companies House", "url": f"https://find-and-update.company-information.service.gov.uk/search/companies?q={q_name}"},
                {"label": "LSE RNS", "url": f"https://www.londonstockexchange.com/stock/{urllib.parse.quote(code_raw)}/company-page"},
                {"label": "Yahoo Cash Flow", "url": yf_cf_url},
            ],
        }

    # 7. Allemagne (.DE)
    if y.endswith(".DE") or mic == "XETR":
        return {
            "zone_code": "DE",
            "zone": "Allemagne (DE)",
            "flag": "🇩🇪",
            "primary_source": "Yahoo Finance + Bundesanzeiger",
            "reliability": "Moyenne",
            "note": "Bon suivi sur le DAX, plus irrégulier sur MDAX/SDAX ; publications légales sur Bundesanzeiger.",
            "links": [
                {"label": "Bundesanzeiger", "url": "https://www.bundesanzeiger.de/"},
                {"label": "Yahoo Cash Flow", "url": yf_cf_url},
            ],
        }

    # 8. Italie (.MI)
    if y.endswith(".MI") or mic == "MTAA":
        return {
            "zone_code": "IT",
            "zone": "Italie (IT)",
            "flag": "🇮🇹",
            "primary_source": "Yahoo Finance + Consob",
            "reliability": "Moyenne",
            "note": "Bon suivi sur le FTSE MIB ; déclarations réglementaires sur Consob.",
            "links": [
                {"label": "Consob (Émetteurs)", "url": "https://www.consob.it/web/consob-and-its-activities/listed-companies"},
                {"label": "Yahoo Cash Flow", "url": yf_cf_url},
            ],
        }

    # 9. Brésil (.SA)
    if y.endswith(".SA") or mic == "BVMF":
        return {
            "zone_code": "BR",
            "zone": "Brésil (BR)",
            "flag": "🇧🇷",
            "primary_source": "Dados Abertos CVM + Yahoo Finance",
            "reliability": "Très bonne",
            "note": "Transparence totale CVM : les CSV annuels DFP sur dados.cvm.gov.br complètent Yahoo en cas de trou sur le Bovespa.",
            "links": [
                {"label": "CVM Dados Abertos", "url": "https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp"},
                {"label": "Yahoo Cash Flow", "url": yf_cf_url},
            ],
        }

    # 10. Japon (.T)
    if y.endswith(".T") or mic == "XTKS":
        return {
            "zone_code": "JP",
            "zone": "Japon (JP)",
            "flag": "🇯🇵",
            "primary_source": "EDINET API (FSA) + Yahoo Finance",
            "reliability": "Excellente (EDINET)",
            "note": "Rapports mensuels de rachats d'actions (自己株券買付状況報告書) publiés sur EDINET (FSA).",
            "links": [
                {"label": "EDINET (FSA Japon)", "url": "https://disclosure2.edinet-fsa.go.jp/"},
                {"label": "Yahoo Cash Flow", "url": yf_cf_url},
            ],
        }

    # 11. Chine / Hong Kong (.HK, .SS, .SZ)
    if y.endswith((".HK", ".SS", ".SZ")) or mic in ("XHKG", "XSHG", "XSHE"):
        return {
            "zone_code": "CN",
            "zone": "Chine / Hong Kong",
            "flag": "🇭🇰",
            "primary_source": "AkShare + HKEXnews / Yahoo",
            "reliability": "Très bonne (AkShare)",
            "note": "Rachats quotidiens publiés via Next Day Disclosure Returns (HKEXnews) et accessibles en open-source via AkShare.",
            "links": [
                {"label": "HKEXnews (Rachats)", "url": "https://www.hkexnews.hk/index.htm"},
                {"label": "Yahoo Cash Flow", "url": yf_cf_url},
            ],
        }

    # 12. Europe (Global : .AS, .MC, .BR, .CO, .OL, .ST, .AT, .HE, .LS, .VI, .IR)
    if y.endswith((".AS", ".MC", ".BR", ".CO", ".OL", ".ST", ".AT", ".HE", ".LS", ".VI", ".IR")) or mic in (
        "XAMS", "XMAD", "XBRU", "XCSE", "XOSL", "XSTO", "XATH", "XHEL", "XLIS", "XWBO", "XDUB"
    ):
        return {
            "zone_code": "EU",
            "zone": "Europe (Global)",
            "flag": "🇪🇺",
            "primary_source": "FMP (Free) + Yahoo Finance",
            "reliability": "Bonne",
            "note": "Normalisation IFRS améliorée via Financial Modeling Prep (clé gratuite 250 req/j) en complément de Yahoo Finance.",
            "links": [
                {"label": "Euronext Live", "url": f"https://live.euronext.com/fr/search_instruments/{q_name}"},
                {"label": "Yahoo Cash Flow", "url": yf_cf_url},
            ],
        }

    # 13. Marchés Émergents (.KS, .KQ, .SI, .NS, .TW, .AE, etc.)
    return {
        "zone_code": "EM",
        "zone": "Marchés Émergents / Autres",
        "flag": "🌍",
        "primary_source": "Yahoo Finance + EODHD (Free)",
        "reliability": "Variable",
        "note": "Couverture variable selon la place (Inde .NS et Taïwan .TW bien couverts ; EODHD Free tier optionnel 20 req/j).",
        "links": [
            {"label": "Yahoo Cash Flow", "url": yf_cf_url},
        ] if yf_cf_url else [],
    }


def _http_get_json_custom(url, headers=None, timeout=10):
    req = urllib.request.Request(url, headers=headers or HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            import gzip
            raw = gzip.decompress(raw)
        return json.loads(raw.decode("utf-8", errors="replace"))


def _load_sec_cik_map():
    global _SEC_CIK_CACHE
    if _SEC_CIK_CACHE is not None:
        return _SEC_CIK_CACHE
    _SEC_CIK_CACHE = {}
    try:
        data = _http_get_json_custom("https://www.sec.gov/files/company_tickers.json", headers=SEC_HEADERS, timeout=12)
        if isinstance(data, dict):
            for entry in data.values():
                tk_sym = str(entry.get("ticker") or "").upper().strip()
                cik_num = entry.get("cik_str")
                if tk_sym and cik_num is not None:
                    _SEC_CIK_CACHE[tk_sym] = str(cik_num).zfill(10)
    except Exception:
        pass
    return _SEC_CIK_CACHE


def fetch_sec_edgar_buybacks(ysym):
    """Récupère les rachats d'actions exacts (XBRL) + budget restant autorisé depuis SEC EDGAR (100% gratuit)."""
    if not ysym or "." in ysym:
        return None
    sym = ysym.strip().upper()
    cik_map = _load_sec_cik_map()
    cik = cik_map.get(sym) or cik_map.get(sym.replace("-", ".")) or cik_map.get(sym.replace("-", ""))
    if not cik:
        return None

    try:
        time.sleep(0.12)  # Respect SEC fair-access limit (<10 req/s)
        facts = _http_get_json_custom(
            f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json",
            headers=SEC_HEADERS,
            timeout=12,
        )
    except Exception:
        return None

    us_gaap = (facts.get("facts") or {}).get("us-gaap") or {}
    dei = (facts.get("facts") or {}).get("dei") or {}

    def extract_annual_tag(ns_dict, tag_names, unit_key="USD", is_duration=True):
        by_year = {}
        for tag in tag_names:
            node = ns_dict.get(tag)
            if not node:
                continue
            entries = (node.get("units") or {}).get(unit_key) or []
            for e in entries:
                form = str(e.get("form") or "")
                if form not in ("10-K", "10-K/A", "20-F", "20-F/A"):
                    continue
                val = safe_float(e.get("val"))
                if val is None:
                    continue
                end_s = str(e.get("end") or "")
                if len(end_s) < 4:
                    continue
                if is_duration:
                    start_s = str(e.get("start") or "")
                    if len(start_s) == 10 and len(end_s) == 10:
                        try:
                            days = (datetime.strptime(end_s, "%Y-%m-%d") - datetime.strptime(start_s, "%Y-%m-%d")).days
                            if days < 300 or days > 400:
                                continue
                        except Exception:
                            pass
                yr = end_s[:4]
                filed = str(e.get("filed") or "")
                prev = by_year.get(yr)
                if prev is None or filed >= prev[1]:
                    by_year[yr] = (abs(val), filed)
            if by_year:
                break
        return {yr: v[0] for yr, v in by_year.items()}

    rep_by_yr = extract_annual_tag(
        us_gaap,
        [
            "PaymentsForRepurchaseOfCommonStock",
            "StockRepurchasedDuringPeriodValue",
            "PaymentsForRepurchaseOfEquity",
            "TreasuryStockValueAcquiredCostMethod",
        ],
        unit_key="USD",
        is_duration=True,
    )
    sh_by_yr = extract_annual_tag(
        us_gaap,
        [
            "WeightedAverageNumberOfDilutedSharesOutstanding",
            "CommonStockSharesOutstanding",
            "WeightedAverageNumberOfSharesOutstandingBasic",
        ],
        unit_key="shares",
        is_duration=True,
    )
    if not sh_by_yr:
        sh_by_yr = extract_annual_tag(
            dei,
            ["EntityCommonStockSharesOutstanding"],
            unit_key="shares",
            is_duration=False,
        )

    # Budget restant autorisé (dernier dépôt 10-K ou 10-Q)
    remaining_auth_m = None
    for auth_tag in (
        "StockRepurchaseProgramRemainingAuthorizedRepurchaseAmount1",
        "StockRepurchaseProgramAuthorizedAmount1",
    ):
        node = us_gaap.get(auth_tag)
        if not node:
            continue
        entries = (node.get("units") or {}).get("USD") or []
        valid_e = [e for e in entries if safe_float(e.get("val")) is not None and e.get("end")]
        if valid_e:
            valid_e.sort(key=lambda x: (str(x.get("end") or ""), str(x.get("filed") or "")))
            latest = valid_e[-1]
            # Vérifie que le dépôt date de moins de 18 mois
            try:
                age_days = (datetime.now(timezone.utc).replace(tzinfo=None) - datetime.strptime(str(latest["end"])[:10], "%Y-%m-%d")).days
                if age_days <= 550:
                    remaining_auth_m = round(abs(float(latest["val"])) / 1e6, 1)
                    break
            except Exception:
                pass

    if not rep_by_yr and not sh_by_yr and remaining_auth_m is None:
        return None

    return {
        "source": "SEC EDGAR (XBRL)",
        "cik": cik,
        "rep_by_yr_m": {yr: round(v / 1e6, 2) for yr, v in rep_by_yr.items()},
        "shares_by_yr_m": {yr: round(v / 1e6, 2) for yr, v in sh_by_yr.items()},
        "remaining_auth_m": remaining_auth_m,
        "edgar_url": f"https://www.sec.gov/edgar/browse/?CIK={cik}",
    }


def fetch_fmp_buybacks(ysym):
    """Optionnel : enrichit les buybacks Europe/Global via Financial Modeling Prep (FMP_API_KEY gratuit, 250 req/j)."""
    api_key = os.environ.get("FMP_API_KEY", "").strip()
    if not api_key or not ysym or _API_QUOTA["fmp"] >= 200:
        return None
    try:
        _API_QUOTA["fmp"] += 1
        url = f"https://financialmodelingprep.com/api/v3/cash-flow-statement/{urllib.parse.quote(ysym)}?limit=6&apikey={urllib.parse.quote(api_key)}"
        rows = _http_get_json_custom(url, timeout=8)
        if not isinstance(rows, list) or not rows:
            return None
        rep_by_yr_m = {}
        for r in rows:
            yr = str(r.get("calendarYear") or str(r.get("date") or "")[:4])
            val = safe_float(r.get("commonStockRepurchased"))
            if yr.isdigit() and val is not None:
                rep_by_yr_m[yr] = round(abs(val) / 1e6, 2)
        if not rep_by_yr_m:
            return None
        return {"source": "FMP (IFRS)", "rep_by_yr_m": rep_by_yr_m, "shares_by_yr_m": {}}
    except Exception:
        return None


def fetch_eodhd_buybacks(ysym):
    """Optionnel : enrichit les marchés émergents via EODHD Free Tier (EODHD_API_KEY, 20 req/j)."""
    api_key = os.environ.get("EODHD_API_KEY", "").strip()
    if not api_key or not ysym or _API_QUOTA["eodhd"] >= 18:
        return None
    try:
        _API_QUOTA["eodhd"] += 1
        url = f"https://eodhd.com/api/fundamentals/{urllib.parse.quote(ysym)}?filter=Financials::Cash_Flow::yearly&api_token={urllib.parse.quote(api_key)}&fmt=json"
        data = _http_get_json_custom(url, timeout=8)
        if not isinstance(data, dict):
            return None
        rep_by_yr_m = {}
        for dt_k, r in data.items():
            yr = str(dt_k)[:4]
            if not yr.isdigit() or not isinstance(r, dict):
                continue
            val = safe_float(r.get("salePurchaseOfStock")) or safe_float(r.get("commonStockRepurchased"))
            if val is not None and val < 0:
                rep_by_yr_m[yr] = round(abs(val) / 1e6, 2)
        if not rep_by_yr_m:
            return None
        return {"source": "EODHD", "rep_by_yr_m": rep_by_yr_m, "shares_by_yr_m": {}}
    except Exception:
        return None


def fetch_akshare_hk_buybacks(ysym):
    """Optionnel : si la librairie open-source akshare est installée, tente d'enrichir les rachats HK/Chine."""
    if not ysym or not ysym.upper().endswith((".HK", ".SS", ".SZ")):
        return None
    try:
        import akshare as ak  # noqa: F401
    except Exception:
        return None
    # Hook prêt dès qu'akshare est ajouté à requirements.txt
    return None


def enrich_buybacks_multi_source(mic_ticker, ysym, name, buybacks):
    """Fusionne les buybacks Yahoo Finance (annuel) avec la meilleure source gratuite de la zone (13 zones)."""
    zmeta = classify_buyback_zone(mic_ticker, ysym, name)
    zcode = zmeta["zone_code"]

    bb = dict(buybacks or {})
    years = list(bb.get("years") or [])
    shares_m = list(bb.get("shares_m") or [])
    buyback_m = list(bb.get("buyback_m") or [])

    yr_map = {}
    for i, yr in enumerate(years):
        yr_map[str(yr)] = {
            "sh": shares_m[i] if i < len(shares_m) else None,
            "rep": buyback_m[i] if i < len(buyback_m) else 0.0,
        }

    active_sources = ["Yahoo Finance (Annuel)"] if years else []
    remaining_auth_m = None
    links = list(zmeta["links"])

    extra = None
    if zcode == "US":
        extra = fetch_sec_edgar_buybacks(ysym)
        if extra and extra.get("edgar_url"):
            # Remplace le lien de recherche générique par la page CIK directe officielle !
            links[0] = {"label": f"SEC EDGAR (CIK {extra['cik']})", "url": extra["edgar_url"]}
            remaining_auth_m = extra.get("remaining_auth_m")
    elif zcode in ("EU", "FR", "DE", "IT", "CH", "GB"):
        if not buyback_m or all((v or 0) == 0 for v in buyback_m):
            extra = fetch_fmp_buybacks(ysym)
    elif zcode == "CN":
        extra = fetch_akshare_hk_buybacks(ysym)
    elif zcode == "EM":
        if not buyback_m or all((v or 0) == 0 for v in buyback_m):
            extra = fetch_eodhd_buybacks(ysym)

    if extra:
        active_sources.insert(0, extra["source"])
        rep_ext = extra.get("rep_by_yr_m") or {}
        sh_ext = extra.get("shares_by_yr_m") or {}
        all_ext_yrs = sorted(set(rep_ext.keys()) | set(sh_ext.keys()))[-6:]
        for yr in all_ext_yrs:
            cur = yr_map.get(yr)
            if cur is None:
                if sh_ext.get(yr) is not None or rep_ext.get(yr) is not None:
                    yr_map[yr] = {"sh": sh_ext.get(yr), "rep": rep_ext.get(yr) or 0.0}
            else:
                if (cur["rep"] is None or cur["rep"] == 0) and rep_ext.get(yr):
                    cur["rep"] = rep_ext[yr]
                if cur["sh"] is None and sh_ext.get(yr):
                    cur["sh"] = sh_ext[yr]

    # Reconstruit les séries chronologiques (jusqu'à 6 exercices max)
    sorted_yrs = sorted(yr_map.keys())[-6:]
    out_years, out_shares, out_buybacks = [], [], []
    for yr in sorted_yrs:
        out_years.append(yr)
        out_shares.append(yr_map[yr]["sh"])
        out_buybacks.append(round(yr_map[yr]["rep"] or 0.0, 2))

    valid_sh = [s for s in out_shares if s is not None and s > 0]
    total_change_pct = bb.get("total_change_pct")
    annual_rate_pct = bb.get("annual_rate_pct")
    if len(valid_sh) >= 2:
        total_change_pct = round(((valid_sh[-1] - valid_sh[0]) / valid_sh[0]) * 100.0, 2)
        n_yrs = max(len(valid_sh) - 1, 1)
        annual_rate_pct = round((((valid_sh[-1] / valid_sh[0]) ** (1.0 / n_yrs)) - 1.0) * 100.0, 2)

    bb.update({
        "years": out_years,
        "shares_m": out_shares,
        "buyback_m": out_buybacks,
        "total_change_pct": total_change_pct,
        "annual_rate_pct": annual_rate_pct,
        "last_buyback_m": out_buybacks[-1] if out_buybacks else None,
        "zone_code": zcode,
        "zone": zmeta["zone"],
        "flag": zmeta["flag"],
        "reliability": zmeta["reliability"],
        "sources": active_sources or [zmeta["primary_source"]],
        "remaining_auth_m": remaining_auth_m,
        "note": zmeta["note"],
        "links": links,
    })
    return bb


def fetch_consensus_estimates(tk, info, price, fair_value_data, is_pence):
    """
    Extrait le tableau Consensus 3 ans (BNPA, Progression %, PER) + Objectif de cours & nb d'analystes
    via tk.earnings_estimate ('0y', '+1y') et tk.info.
    Ne fabrique jamais d'estimations : renvoie None sur les cases non couvertes.
    """
    now_yr = datetime.now(timezone.utc).year
    fv_years = (fair_value_data or {}).get("years") or []
    fv_eps = (fair_value_data or {}).get("eps") or []

    # Détermination des 3 années (N-1 réel, N en cours est., N+1 est.)
    last_actual_yr = None
    last_actual_eps = None
    for y_s, e_v in zip(fv_years, fv_eps):
        if e_v is not None and str(y_s).isdigit():
            last_actual_yr = int(y_s)
            last_actual_eps = safe_float(e_v)

    base_yr = last_actual_yr if (last_actual_yr and abs(now_yr - last_actual_yr) <= 2) else (now_yr - 1)
    yr_labels = [str(base_yr), str(base_yr + 1), str(base_yr + 2)]

    eps_0 = last_actual_eps
    eps_1 = None
    eps_2 = None
    g_1_raw = None
    g_2_raw = None
    analysts_eps = None

    def normalize_eps(val):
        v = safe_float(val)
        if v is None:
            return None
        # Protection Londres (GBp vs GBP) : évite de mélanger pence et livres
        if is_pence and price and price > 0 and abs(v) > price * 1.5:
            v = v * 0.01
        return round(v, 2)

    try:
        ee = tk.earnings_estimate
        if ee is not None and not ee.empty:
            idx_lower = {str(k).strip().lower(): k for k in ee.index}
            if "0y" in idx_lower:
                row0 = ee.loc[idx_lower["0y"]]
                y_ago = normalize_eps(row0.get("yearAgoEps"))
                if y_ago is not None:
                    eps_0 = y_ago
                eps_1 = normalize_eps(row0.get("avg"))
                g0 = safe_float(row0.get("growth"))
                if g0 is not None:
                    g_1_raw = round(g0 * 100.0, 1)
                n_an = safe_float(row0.get("numberOfAnalysts"))
                if n_an and n_an > 0:
                    analysts_eps = int(round(n_an))
            if "+1y" in idx_lower:
                row1 = ee.loc[idx_lower["+1y"]]
                eps_2 = normalize_eps(row1.get("avg"))
                g1 = safe_float(row1.get("growth"))
                if g1 is not None:
                    g_2_raw = round(g1 * 100.0, 1)
                if analysts_eps is None:
                    n_an = safe_float(row1.get("numberOfAnalysts"))
                    if n_an and n_an > 0:
                        analysts_eps = int(round(n_an))
    except Exception:
        pass

    # Repli léger via tk.info uniquement si données officielles présentes (trailingEps / forwardEps)
    if eps_0 is None:
        eps_0 = normalize_eps(info.get("trailingEps"))
    if eps_1 is None and eps_2 is None:
        fwd_eps = normalize_eps(info.get("forwardEps"))
        if fwd_eps is not None:
            eps_1 = fwd_eps

    # Calcul des progressions YoY (%)
    def calc_growth(prev_v, cur_v, fallback_g):
        if prev_v is not None and cur_v is not None and prev_v > 0:
            pct = ((cur_v - prev_v) / prev_v) * 100.0
            if -200.0 <= pct <= 500.0:
                return round(pct, 1)
        return fallback_g

    growth_1 = calc_growth(eps_0, eps_1, g_1_raw)
    growth_2 = calc_growth(eps_1, eps_2, g_2_raw)

    def calc_per(e_val):
        if price and price > 0 and e_val is not None and e_val > 0:
            r = price / e_val
            if 0 < r < 250:
                return round(r, 1)
        return None

    scale_target = 0.01 if is_pence else 1.0
    t_mean = safe_float(info.get("targetMeanPrice"))
    t_low = safe_float(info.get("targetLowPrice"))
    t_high = safe_float(info.get("targetHighPrice"))
    if t_mean is not None:
        t_mean = round(t_mean * scale_target, 2)
    if t_low is not None:
        t_low = round(t_low * scale_target, 2)
    if t_high is not None:
        t_high = round(t_high * scale_target, 2)

    an_count = safe_float(info.get("numberOfAnalystOpinions"))
    an_count = int(round(an_count)) if (an_count and an_count > 0) else analysts_eps
    rec_key = str(info.get("recommendationKey") or "").strip().lower() or None

    return {
        "years": yr_labels,
        "eps": [eps_0, eps_1, eps_2],
        "growth_pct": [None, growth_1, growth_2],
        "per": [calc_per(eps_0), calc_per(eps_1), calc_per(eps_2)],
        "target_mean": t_mean,
        "target_low": t_low,
        "target_high": t_high,
        "analyst_count": an_count,
        "recommendation": rec_key,
    }


def fetch_stock_data(mic_ticker, meta):
    ysym = meta.get("yahoo")
    if not ysym:
        return None

    tk = yf.Ticker(ysym)
    # Historique JOURNALIER jusqu'à 25 ans (corrige le bug yfinance sur Adj Close hebdomadaire + capture chaque dividende)
    hist_d = tk.history(period="max", interval="1d", auto_adjust=False, actions=True)
    is_daily_fetched = hist_d is not None and not hist_d.empty and len(hist_d) >= 20
    if not is_daily_fetched:
        hist_d = tk.history(period="max", interval="1wk", auto_adjust=False, actions=True)

    info = {}
    try:
        info = tk.info or {}
    except Exception:
        info = {}

    raw_curr = str(info.get("currency") or "").strip()
    is_pence = raw_curr in ("GBp", "GBX")
    scale = 0.01 if is_pence else 1.0

    raw_close = pd.Series(dtype=float)
    yf_adj_close = pd.Series(dtype=float)
    splits_series = pd.Series(dtype=float)
    div_dict = {}
    div_sources = []

    if hist_d is not None and not hist_d.empty:
        if "Close" in hist_d.columns:
            raw_close = hist_d["Close"].dropna() * scale
        if "Adj Close" in hist_d.columns and not hist_d["Adj Close"].dropna().empty:
            yf_adj_close = hist_d["Adj Close"].dropna() * scale
        if "Stock Splits" in hist_d.columns:
            sp = hist_d["Stock Splits"]
            sp = sp[sp > 0]
            if not sp.empty:
                if sp.index.tz is not None:
                    sp.index = sp.index.tz_localize(None)
                splits_series = sp
        if "Dividends" in hist_d.columns:
            dv = hist_d["Dividends"]
            dv = dv[dv > 0]
            if not dv.empty:
                if dv.index.tz is not None:
                    dv.index = dv.index.tz_localize(None)
                for dt_i, amt_i in dv.items():
                    div_dict[dt_i.normalize()] = round(float(amt_i) * scale, 6)
                div_sources.append("Yahoo 1d")

    # Source complémentaire 1 : tk.dividends
    try:
        tk_divs = tk.dividends
        if tk_divs is not None and not tk_divs.empty:
            if tk_divs.index.tz is not None:
                tk_divs.index = tk_divs.index.tz_localize(None)
            extra_tk = {dt_i.normalize(): round(float(amt_i) * scale, 6) for dt_i, amt_i in tk_divs.items() if amt_i > 0}
            before_n = len(div_dict)
            div_dict = merge_dividend_dicts(div_dict, extra_tk)
            if len(div_dict) > before_n and "Yahoo Div" not in div_sources:
                div_sources.append("Yahoo Div")
    except Exception:
        pass

    # Source complémentaire 2 : API officielle publique Nasdaq pour les titres US (NYSE / NASDAQ)
    mic = (mic_ticker.split(":")[0] if ":" in mic_ticker else "").upper()
    if mic in ("XNAS", "XNYS"):
        nasdaq_divs = fetch_nasdaq_official_dividends(mic_ticker, ysym, splits_series)
        if nasdaq_divs:
            before_n = len(div_dict)
            div_dict = merge_dividend_dicts(div_dict, nasdaq_divs)
            if len(div_dict) > before_n or before_n == 0:
                div_sources.append("Nasdaq API")

    # Source complémentaire 3 : Yahoo Chart v8 direct (events=div,split) si aucun dividende trouvé malgré rendement déclaré
    est_yield = safe_float(info.get("dividendYield"), 0.0) or 0.0
    if len(div_dict) == 0 and est_yield > 0.001:
        v8_divs = fetch_yahoo_v8_dividends(ysym, scale)
        if v8_divs:
            div_dict = merge_dividend_dicts(div_dict, v8_divs)
            div_sources.append("Yahoo v8")

    raw_daily = clean_price_series(raw_close, max_years=25)
    yf_adj_daily = clean_price_series(yf_adj_close, max_years=25)

    # Source complémentaire 4 : Stooq (secours Europe/US/UK/JP/HK) si aucun dividende mais rendement > 0.2%
    if len(div_dict) == 0 and est_yield > 0.002 and not raw_daily.empty:
        stooq_s = clean_price_series(fetch_stooq_adj_series(mic_ticker, ysym), max_years=25)
        if not stooq_s.empty and len(stooq_s) >= int(len(raw_daily) * 0.7):
            yf_adj_daily = stooq_s
            div_sources.append("Stooq")

    # Reconstruction mathématique exacte de la série "Avec dividendes réinvestis" (Total Return) en journalier
    adj_daily, div_count, div_total = reconstruct_total_return_series(raw_daily, yf_adj_daily, div_dict)

    # Ré-échantillonnage hebdomadaire synchronisé (W-FRI) APRÈS ajustement dividendes
    if is_daily_fetched and len(raw_daily) > 260:
        try:
            adj_clean = adj_daily.resample("W-FRI").last().dropna()
            raw_clean = raw_daily.resample("W-FRI").last().dropna()
            common_idx = adj_clean.index.intersection(raw_clean.index)
            adj_clean = adj_clean.loc[common_idx]
            raw_clean = raw_clean.loc[common_idx]
            is_weekly = True
        except Exception:
            adj_clean, raw_clean, is_weekly = adj_daily, raw_daily, False
    else:
        adj_clean, raw_clean = adj_daily, raw_daily
        is_weekly = not is_daily_fetched

    price = safe_float(info.get("currentPrice")) or safe_float(info.get("regularMarketPrice"))
    if price is not None:
        price = price * scale
    elif not raw_clean.empty:
        price = float(raw_clean.iloc[-1])
    elif not adj_clean.empty:
        price = float(adj_clean.iloc[-1])

    if not price or price <= 0:
        return None

    low52 = safe_float(info.get("fiftyTwoWeekLow"))
    high52 = safe_float(info.get("fiftyTwoWeekHigh"))
    ref_1y = raw_clean if not raw_clean.empty else adj_clean
    if low52 is not None:
        low52 *= scale
    elif not ref_1y.empty:
        cutoff_1y = ref_1y.index[-1] - pd.DateOffset(years=1)
        last_1y = ref_1y[ref_1y.index >= cutoff_1y]
        if not last_1y.empty:
            low52 = float(last_1y.min())

    if high52 is not None:
        high52 *= scale
    elif not ref_1y.empty:
        cutoff_1y = ref_1y.index[-1] - pd.DateOffset(years=1)
        last_1y = ref_1y[ref_1y.index >= cutoff_1y]
        if not last_1y.empty:
            high52 = float(last_1y.max())

    target = safe_float(info.get("targetMeanPrice"))
    if target is not None:
        target *= scale

    reg_5y = compute_log_regression(adj_clean, years=5, proj_years=1)
    reg_3y = compute_log_regression(adj_clean, years=3, proj_years=1)
    reg_full_adj = compute_log_regression(adj_clean, years=None, proj_years=1)
    reg_full_raw = compute_log_regression(raw_clean, years=None, proj_years=1)
    div_cagr_boost = 0.0
    if reg_full_adj and reg_full_raw:
        div_cagr_boost = round(reg_full_adj["cagr"] - reg_full_raw["cagr"], 4)

    reg_series = None
    if len(adj_clean) >= 10:
        reg_series = {
            "dates": [d.strftime("%Y-%m-%d") for d in adj_clean.index],
            "prices": [round(float(v), 2) for v in adj_clean.values],
            "raw_prices": [round(float(v), 2) for v in raw_clean.values],
            "adjusted": True,
            "freq": "weekly" if is_weekly else "daily",
            "div_count": int(div_count),
            "div_total": round(float(div_total), 2),
            "div_cagr_boost": div_cagr_boost,
            "div_sources": div_sources,
            "has_dividends": bool(div_count > 0 or abs(div_cagr_boost) >= 0.001),
        }

    valuation, buybacks, fair_value_data, quant = compute_valuation_and_buybacks(
        tk, raw_clean if not raw_clean.empty else adj_clean, info, is_pence
    )
    buybacks = enrich_buybacks_multi_source(mic_ticker, ysym, meta.get("name", ""), buybacks)
    consensus_data = fetch_consensus_estimates(tk, info, price, fair_value_data, is_pence)
    dividends = compute_dividend_history(
        div_dict, raw_daily, price, info, div_sources, scale=scale, eps_ttm=(fair_value_data or {}).get("eps_ttm")
    )

    website = str(info.get("website") or "").strip()
    domain = ""
    if website:
        domain = website.replace("https://", "").replace("http://", "").split("/")[0].replace("www.", "")

    country = str(info.get("country") or "").strip() or None

    return {
        "yahoo": ysym,
        "domain": domain or None,
        "country": country,
        "price": round(price, 2),
        "low52": round(low52, 2) if low52 else None,
        "high52": round(high52, 2) if high52 else None,
        "consensus": round(target, 2) if target else None,
        "dividend_yield": round(safe_float(info.get("dividendYield"), 0.0), 4),
        "market_cap": safe_float(info.get("marketCap")),
        "reg_5y": reg_5y,
        "reg_3y": reg_3y,
        "reg_series": reg_series,
        "valuation": valuation,
        "buybacks": buybacks,
        "fair_value_data": fair_value_data,
        "quant": quant,
        "consensus_data": consensus_data,
        "dividends": dividends,
        "live_analytics": True,
    }


def main():
    existing = {}
    if os.path.exists(OUTPUT_FILE):
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                existing = json.load(f)
        except Exception:
            existing = {}

    # Fusion optionnelle avec custom_tickers.json si vous ajoutez de nouvelles valeurs
    all_tickers = dict(TICKERS)
    if os.path.exists(CUSTOM_TICKERS_FILE):
        try:
            with open(CUSTOM_TICKERS_FILE, "r", encoding="utf-8") as f:
                all_tickers.update(json.load(f))
        except Exception as e:
            print(f"[WARN] Impossible de lire {CUSTOM_TICKERS_FILE}: {e}")

    print("=== 1/2 Mise à jour des taux de change FX ===")
    fx = fetch_fx_rates(existing.get("fx"))
    print("FX:", fx)

    print(f"=== 2/2 Mise à jour de {len(all_tickers)} valeurs ===")
    stocks_out = dict(existing.get("stocks", {}))
    success, failed = 0, 0

    for idx, (mic, meta) in enumerate(all_tickers.items(), start=1):
        if not meta.get("yahoo"):
            continue
        try:
            res = fetch_stock_data(mic, meta)
            if res:
                stocks_out[mic] = res
                success += 1
                z = (res.get("reg_5y") or {}).get("z_score")
                print(f"[{idx:3d}/{len(all_tickers)}] OK  {mic:14s} -> {res['price']:10.2f} | Z5Y={z}")
            else:
                failed += 1
                print(f"[{idx:3d}/{len(all_tickers)}] VID {mic:14s} (données précédentes conservées)")
        except Exception as e:
            failed += 1
            print(f"[{idx:3d}/{len(all_tickers)}] ERR {mic:14s}: {e}")
        # Pause courte pour éviter le rate-limit Yahoo Finance
        time.sleep(0.35)

    now_utc = datetime.now(timezone.utc)
    payload = {
        "updated_at": now_utc.isoformat(),
        "updated_label": now_utc.strftime("%d/%m/%Y %H:%M UTC"),
        "source": "yfinance (GitHub Actions)",
        "stats": {
            "total": len(all_tickers),
            "success": success,
            "failed": failed,
        },
        "fx": fx,
        "stocks": stocks_out,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))

    print(f"\nTerminé ! {success} réussies, {failed} ignorées/erreurs -> {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
