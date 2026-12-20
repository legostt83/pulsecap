#!/usr/bin/env python3
"""
PulseCap v5.1 (Historique 6–11 ex. : SEC multi-tags + 40-F + Priorité SEC + Yahoo Fundamentals-Timeseries + FMP < 8 ex. + Persistance cumulative) — Moteur multi-sources profond (News Flow Zéro-0 + Catalyseurs + Quantitatif anti-reclassement + Valorisation 5-10 ans + Shareholder Returns + Quantitatif 10 ans) (Valorisation 10 ans P/E, Forward P/E, PEG, P/FCF, PFG, P/OCF, P/S, P/B + Repères sectoriels + Shareholder Returns + Quantitatif 10 ans) (Shareholder Returns & Yield 10 ans + Cap & Buybacks trimestriel + Quantitatif 10 ans SEC XBRL/IFRS/Yahoo/FMP/EODHD)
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
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import numpy as np
import pandas as pd
import yfinance as yf

OUTPUT_FILE = "market_data.json"
CUSTOM_TICKERS_FILE = "custom_tickers.json"
SCORE_HISTORY_FILE = "score_history.json"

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
  "XNAS:SPCX": {
    "yahoo": "SPCX",
    "name": "SpaceX",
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


def _pick_first_valid(*vals):
    for v in vals:
        if v is not None and not (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
            return v
    return None



def compute_standard_fcf_ttm(tk, info, cf_annual=None, merged_annual=None, ysym=""):
    """
    Calcule le Free Cash Flow Standard TTM = Operating Cash Flow - |CapEx|
    afin d'éviter les distorsions extrêmes de Yahoo info['freeCashflow'] (qui renvoie
    un Levered Free Cash Flow incluant BFR/dette/M&A — ex. 142 M€ au lieu de 1 434 M€ sur Prysmian).

    Hiérarchie multi-niveaux :
      1. tk.ttm_cashflow (OCF - |CapEx| ou ligne Free Cash Flow standard)
      2. tk.quarterly_cashflow (somme des 4 derniers trimestres ou 2 derniers semestres)
      3. OCF TTM (info['operatingCashflow']) - |CapEx| du dernier exercice annuel
      4. Dernier exercice annuel audité (OCF - |CapEx| dans cf_annual / merged_annual)
      5. info['freeCashflow'] uniquement en tout dernier recours (et contrôlé)
    Retourne (fcf_val, method_label).
    """
    info = info or {}

    # Références annuelles auditées (Standard FCF, OCF, CapEx du dernier FY connu)
    last_fy_fcf, last_fy_ocf, last_fy_capex = None, None, None
    if isinstance(merged_annual, dict) and merged_annual:
        for yr in sorted([y for y in merged_annual.keys() if str(y).isdigit()], reverse=True):
            rec = merged_annual[yr] or {}
            ocf_y = safe_float(rec.get("ocf"))
            cap_y = safe_float(rec.get("capex"))
            fcf_y = safe_float(rec.get("fcf"))
            if ocf_y is not None and cap_y is not None:
                fcf_std_y = ocf_y - abs(cap_y)
            else:
                fcf_std_y = fcf_y
            if fcf_std_y is not None or ocf_y is not None:
                last_fy_fcf = fcf_std_y
                last_fy_ocf = ocf_y
                last_fy_capex = abs(cap_y) if cap_y is not None else None
                break

    if last_fy_fcf is None and cf_annual is not None and not getattr(cf_annual, "empty", True):
        try:
            r_ocf = find_row(cf_annual, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
            r_cap = find_row(cf_annual, ["Capital Expenditure", "Purchase Of PPE"])
            r_fcf = find_row(cf_annual, ["Free Cash Flow"])
            for col in sorted(list(cf_annual.columns), reverse=True):
                ocf_y = safe_float(r_ocf.get(col)) if (r_ocf is not None and col in r_ocf.index) else None
                cap_y = safe_float(r_cap.get(col)) if (r_cap is not None and col in r_cap.index) else None
                fcf_y = safe_float(r_fcf.get(col)) if (r_fcf is not None and col in r_fcf.index) else None
                if ocf_y is not None and cap_y is not None:
                    last_fy_fcf = ocf_y - abs(cap_y)
                    last_fy_ocf = ocf_y
                    last_fy_capex = abs(cap_y)
                    break
                elif fcf_y is not None:
                    last_fy_fcf = fcf_y
                    last_fy_ocf = ocf_y
                    last_fy_capex = abs(cap_y) if cap_y is not None else None
                    break
        except Exception:
            pass

    ocf_ttm_info = safe_float(info.get("operatingCashflow"))

    def _is_aberrant_drop(cand_fcf):
        """Rejette une chute artificielle du FCF (<30% du dernier FY) quand l'OCF TTM reste sain."""
        if cand_fcf is None or last_fy_fcf is None or last_fy_fcf <= 0:
            return False
        if cand_fcf < 0.30 * last_fy_fcf:
            if ocf_ttm_info is not None and last_fy_ocf and last_fy_ocf > 0:
                if ocf_ttm_info >= 0.72 * last_fy_ocf:
                    return True
        return False

    # 1. Yahoo Finance ttm_cashflow (standard OCF - |CapEx|)
    if tk is not None:
        try:
            tcf = getattr(tk, "ttm_cashflow", None)
            if tcf is not None and not tcf.empty:
                r_ocf = find_row(tcf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
                r_cap = find_row(tcf, ["Capital Expenditure", "Purchase Of PPE"])
                r_fcf = find_row(tcf, ["Free Cash Flow"])
                col0 = tcf.columns[0]
                ocf_t = safe_float(r_ocf.get(col0)) if (r_ocf is not None and col0 in r_ocf.index) else None
                cap_t = safe_float(r_cap.get(col0)) if (r_cap is not None and col0 in r_cap.index) else None
                fcf_t = safe_float(r_fcf.get(col0)) if (r_fcf is not None and col0 in r_fcf.index) else None
                cand = (ocf_t - abs(cap_t)) if (ocf_t is not None and cap_t is not None) else fcf_t
                if cand is not None and not _is_aberrant_drop(cand):
                    return cand, "Standard FCF TTM (OCF−CapEx)"
        except Exception:
            pass

    # 2. Yahoo Finance quarterly_cashflow (somme 4 trimestres ou 2 semestres récents)
    if tk is not None:
        try:
            qcf = tk.quarterly_cashflow
            if qcf is not None and not qcf.empty:
                r_ocf = find_row(qcf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
                r_cap = find_row(qcf, ["Capital Expenditure", "Purchase Of PPE"])
                r_fcf = find_row(qcf, ["Free Cash Flow"])
                pts = []
                for col in sorted(list(qcf.columns)):
                    if not hasattr(col, "year"):
                        continue
                    ocf_q = safe_float(r_ocf.get(col)) if (r_ocf is not None and col in r_ocf.index) else None
                    cap_q = safe_float(r_cap.get(col)) if (r_cap is not None and col in r_cap.index) else None
                    fcf_q = safe_float(r_fcf.get(col)) if (r_fcf is not None and col in r_fcf.index) else None
                    val_q = (ocf_q - abs(cap_q)) if (ocf_q is not None and cap_q is not None) else fcf_q
                    if val_q is not None:
                        pts.append((pd.Timestamp(col), float(val_q)))
                if len(pts) >= 2:
                    latest_dt = pts[-1][0]
                    recent = [p for p in pts if (latest_dt - p[0]).days <= 500]
                    if len(recent) >= 2:
                        gaps = [(recent[i][0] - recent[i - 1][0]).days for i in range(1, len(recent))]
                        med_gap = float(np.median(gaps)) if gaps else 90.0
                        cand_q, lbl_q = None, None
                        if 55 <= med_gap <= 125 and len(recent) >= 4:
                            last4 = recent[-4:]
                            if (last4[-1][0] - last4[0][0]).days <= 395:
                                cand_q = sum(v for _, v in last4)
                                lbl_q = "Standard FCF LTM (4T)"
                        elif 140 <= med_gap <= 225 and len(recent) >= 2:
                            last2 = recent[-2:]
                            if (last2[-1][0] - last2[0][0]).days <= 240:
                                cand_q = sum(v for _, v in last2)
                                lbl_q = "Standard FCF LTM (2S)"
                        # Garde-fou contre les colonnes cumulatives YTD
                        if cand_q is not None:
                            ytd_distorted = (
                                last_fy_fcf is not None and last_fy_fcf > 0
                                and cand_q > 2.6 * last_fy_fcf
                                and (ocf_ttm_info is None or not last_fy_ocf or ocf_ttm_info < 2.1 * last_fy_ocf)
                            )
                            if not ytd_distorted and not _is_aberrant_drop(cand_q):
                                return cand_q, lbl_q
        except Exception:
            pass

    # 3. OCF TTM standard - |CapEx| du dernier exercice (fiable même sans trimestriel complet)
    if ocf_ttm_info is not None and last_fy_capex is not None:
        est_fcf = ocf_ttm_info - abs(last_fy_capex)
        if est_fcf > 0 and not _is_aberrant_drop(est_fcf):
            if last_fy_ocf is None or last_fy_ocf <= 0 or (0.35 <= (ocf_ttm_info / last_fy_ocf) <= 2.8):
                return est_fcf, "Standard FCF (OCF TTM − CapEx FY)"

    # 4. Dernier exercice annuel audité (OCF - |CapEx|)
    if last_fy_fcf is not None:
        return last_fy_fcf, "Standard FCF (Dernier FY)"

    # 5. Ultime recours : info['freeCashflow'] (uniquement si aucune donnée Cash Flow standard disponible)
    lfcf = safe_float(info.get("freeCashflow"))
    if lfcf is not None:
        return lfcf, "Yahoo LFCF (repli)"
    return None, None


def compute_valuation_and_buybacks(tk, hist_close, info, is_pence):
    """Extrait l'historique PER / P-FCF, buybacks, données Prix Juste et les agrégats annuels bruts (yfinance)."""
    val_years, pe_vals, pfcf_vals = [], [], []
    bb_years, shares_m, buyback_m = [], [], []
    fv_years, fv_eps, fv_fcf_ps, fv_prices = [], [], [], []
    yf_annual_records = {}
    scale = 0.01 if is_pence else 1.0

    try:
        fin = tk.financials
        cf = tk.cashflow
        bs = tk.balance_sheet
    except Exception:
        fin, cf, bs = None, None, None

    # Income statement rows
    rev_row = find_row(fin, ["Total Revenue", "Operating Revenue", "Revenue"])
    gp_row = find_row(fin, ["Gross Profit"])
    cor_row = find_row(fin, ["Cost Of Revenue", "Reconciled Cost Of Revenue"])
    eps_row = find_row(fin, ["Diluted EPS", "Basic EPS"])
    shares_row = find_row(fin, ["Diluted Average Shares", "Basic Average Shares"])
    bs_shares_row = find_row(bs, ["Ordinary Shares Number", "Share Issued", "Common Stock Shares Outstanding"])
    net_inc_row = find_row(fin, ["Net Income", "Net Income Common Stockholders", "Net Income Continuous Operations"])
    ebit_row = find_row(fin, ["EBIT", "Operating Income", "Total Operating Income As Reported"])
    op_inc_row = find_row(fin, ["Operating Income", "Total Operating Income As Reported", "EBIT"])
    ebitda_row = find_row(fin, ["EBITDA", "Normalized EBITDA"])
    pretax_row = find_row(fin, ["Pretax Income"])
    tax_row = find_row(fin, ["Tax Provision"])
    int_row = find_row(fin, ["Interest Expense", "Interest Expense Non Operating", "Net Interest Income"])
    da_row = find_row(fin, ["Reconciled Depreciation", "Depreciation And Amortization In Income Statement"])

    # Cash flow rows
    fcf_row = find_row(cf, ["Free Cash Flow"])
    ocf_row = find_row(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
    capex_row = find_row(cf, ["Capital Expenditure", "Purchase Of PPE"])
    sbc_row = find_row(cf, ["Stock Based Compensation", "Share Based Compensation"])
    da_cf_row = find_row(cf, ["Depreciation And Amortization", "Depreciation Amortization Depletion"])
    repurchase_row = find_row(cf, [
        "Repurchase Of Capital Stock",
        "Common Stock Payments",
        "Repurchase Of Common Stock",
        "Purchase Of Treasury Stock",
        "Payments For Repurchase Of Common Stock",
        "Treasury Stock",
    ])
    issuance_row = find_row(cf, [
        "Issuance Of Capital Stock",
        "Common Stock Issuance",
        "Proceeds From Stock Option Exercised",
    ])
    net_stock_row = find_row(cf, [
        "Net Common Stock Issuance",
        "Net Issuance Payments Of Common Stock",
    ])
    div_paid_row = find_row(cf, [
        "Cash Dividends Paid",
        "Common Stock Dividend Paid",
        "Payment Of Dividends",
    ])
    net_debt_iss_row = find_row(cf, [
        "Net Issuance Payments Of Debt",
        "Net Long Term Debt Issuance",
    ])
    debt_repay_row = find_row(cf, [
        "Repayment Of Debt",
        "Long Term Debt Payments",
    ])
    debt_iss_row = find_row(cf, [
        "Issuance Of Debt",
        "Long Term Debt Issuance",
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
    tot_assets_row = find_row(bs, ["Total Assets"])
    curr_liab_row = find_row(bs, ["Current Liabilities", "Total Current Liabilities"])

    def get_col_val(row, col):
        if row is None:
            return None
        if col in row.index:
            return safe_float(row.get(col))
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
        gp = get_col_val(gp_row, col)
        if gp is None and rev is not None:
            cor = get_col_val(cor_row, col)
            if cor is not None:
                gp = rev - abs(cor)
        ni = get_col_val(net_inc_row, col)
        eps = get_col_val(eps_row, col)
        sh = get_col_val(shares_row, col) or get_col_val(bs_shares_row, col)
        if (not sh or sh <= 0) and ni is not None and eps is not None and abs(eps) > 1e-6:
            inferred_sh = ni / eps
            if inferred_sh > 1e4:
                sh = inferred_sh
        if (not sh or sh <= 0):
            sh = safe_float(info.get("sharesOutstanding"))
        if sh and sh > 0:
            bb_years.append(yr_label)
            shares_m.append(round(sh / 1e6, 2))
            rep = get_col_val(repurchase_row, col) or 0.0
            buyback_m.append(round(abs(rep) / 1e6, 2) if rep else 0.0)

        if eps is None and ni is not None and sh and sh > 0:
            eps = ni / sh

        ocf = get_col_val(ocf_row, col)
        capex = get_col_val(capex_row, col)
        if ocf is not None and capex is not None:
            fcf = ocf - abs(capex)
        else:
            fcf = get_col_val(fcf_row, col)

        sbc = get_col_val(sbc_row, col)
        ebit = get_col_val(ebit_row, col)
        op_inc = get_col_val(op_inc_row, col)
        if op_inc is None:
            op_inc = ebit
        if ebit is None:
            ebit = op_inc
        ebitda = get_col_val(ebitda_row, col)
        if ebitda is None and ebit is not None:
            da = get_col_val(da_row, col) or get_col_val(da_cf_row, col)
            if da is not None:
                ebitda = ebit + abs(da)

        pretax = get_col_val(pretax_row, col)
        tax_prov = get_col_val(tax_row, col)
        int_exp = get_col_val(int_row, col)
        tot_debt = get_col_val(tot_debt_row, col)
        cash = get_col_val(cash_row, col)
        equity = get_col_val(equity_row, col)
        inv_cap = get_col_val(inv_cap_row, col)
        net_debt = get_col_val(net_debt_row, col)
        tot_assets = get_col_val(tot_assets_row, col)
        curr_liab = get_col_val(curr_liab_row, col)

        rep_v = get_col_val(repurchase_row, col)
        iss_v = get_col_val(issuance_row, col)
        net_st_v = get_col_val(net_stock_row, col)
        gross_bb = abs(rep_v) if (rep_v is not None and rep_v != 0) else (abs(net_st_v) if (net_st_v is not None and net_st_v < 0) else None)
        gross_iss = abs(iss_v) if (iss_v is not None and iss_v > 0) else (abs(net_st_v) if (net_st_v is not None and net_st_v > 0) else None)
        if net_st_v is not None:
            net_bb = -net_st_v  # négatif sur Yahoo CashFlow = rachat net -> positif en retour actionnaire
        elif gross_bb is not None or gross_iss is not None:
            net_bb = (gross_bb or 0.0) - (gross_iss or 0.0)
        else:
            net_bb = None

        div_p_v = get_col_val(div_paid_row, col)
        div_paid_pos = abs(div_p_v) if div_p_v is not None else None

        net_d_v = get_col_val(net_debt_iss_row, col)
        d_rep_v = get_col_val(debt_repay_row, col)
        d_iss_v = get_col_val(debt_iss_row, col)
        if net_d_v is not None:
            debt_repay_pos = -net_d_v  # négatif sur Yahoo CashFlow = remboursement net de dette -> positif
        elif d_rep_v is not None or d_iss_v is not None:
            debt_repay_pos = abs(d_rep_v or 0.0) - abs(d_iss_v or 0.0)
        else:
            debt_repay_pos = None

        if any(v is not None for v in (rev, ni, fcf, equity, tot_debt, cash)):
            yf_annual_records[yr_label] = {
                "rev": rev,
                "gp": gp,
                "op_inc": op_inc,
                "ebit": ebit,
                "ebitda": ebitda,
                "ni": ni,
                "eps": eps,
                "ocf": ocf,
                "capex": abs(capex) if capex is not None else None,
                "fcf": fcf,
                "sbc": abs(sbc) if sbc is not None else None,
                "pretax": pretax,
                "tax": tax_prov,
                "int_exp": abs(int_exp) if int_exp is not None else None,
                "cash": cash,
                "debt": tot_debt,
                "net_debt": net_debt,
                "equity": equity,
                "inv_cap": inv_cap,
                "assets": tot_assets,
                "curr_liab": curr_liab,
                "shares": sh,
                "yr_price": yr_price,
                "employees": None,
                "div_paid": div_paid_pos,
                "buyback": gross_bb,
                "issuance": gross_iss,
                "net_buyback": net_bb,
                "debt_repay": debt_repay_pos,
            }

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
    fcf_ttm, fcf_method = compute_standard_fcf_ttm(tk, info, cf_annual=cf, merged_annual=yf_annual_records)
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

    return valuation, buybacks, fair_value_data, yf_annual_records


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
_SEC_FACTS_CACHE = {}
_RF_10Y_USD = None
_API_QUOTA = {"fmp": 0, "eodhd": 0, "finnhub": 0, "gemini": 0}

# Correspondance des grands groupes européens / internationaux cotés en Europe mais déposant aussi un 20-F officiel à la SEC (10+ ans d'historique XBRL gratuit!)
SEC_CROSS_TICKERS = {
    "ASML.AS": "ASML",
    "SAP.DE": "SAP",
    "RACE.MI": "RACE",
    "NOVO-B.CO": "NVO",
    "ARGX.BR": "ARGX",
    "TTE.PA": "TTE",
    "SAN.PA": "SNY",
    "STMPA.PA": "STM",
    "EQNR.OL": "EQNR",
    "ABBN.SW": "ABB",
}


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


def _get_sec_companyfacts(ysym):
    """Charge et met en cache les faits XBRL SEC EDGAR pour les titres US et les émetteurs 20-F / 40-F."""
    if not ysym:
        return None, None
    up = ysym.strip().upper()
    lookup_sym = SEC_CROSS_TICKERS.get(up) if "." in up else up
    if not lookup_sym:
        return None, None
    if lookup_sym in _SEC_FACTS_CACHE:
        return _SEC_FACTS_CACHE[lookup_sym]

    cik_map = _load_sec_cik_map()
    cik = cik_map.get(lookup_sym) or cik_map.get(lookup_sym.replace("-", ".")) or cik_map.get(lookup_sym.replace("-", ""))
    if not cik:
        _SEC_FACTS_CACHE[lookup_sym] = (None, None)
        return None, None

    try:
        time.sleep(0.12)  # Respect SEC fair-access limit (<10 req/s)
        facts = _http_get_json_custom(
            f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json",
            headers=SEC_HEADERS,
            timeout=14,
        )
        _SEC_FACTS_CACHE[lookup_sym] = (cik, facts)
        return cik, facts
    except Exception:
        _SEC_FACTS_CACHE[lookup_sym] = (cik, None)
        return cik, None


def _extract_sec_annual_series(facts, namespaces, tag_names, preferred_units, is_duration=True, max_years=11):
    """Extrait jusqu'à 11 exercices annuels (10-K / 20-F / 40-F) depuis SEC EDGAR companyfacts en fusionnant tous les tags par priorité."""
    if not facts or not isinstance(facts, dict):
        return {}
    f_root = facts.get("facts") or {}
    by_year = {}  # yr -> (val, filed, prio)
    prio = 0
    for ns in namespaces:
        ns_dict = f_root.get(ns) or {}
        if not ns_dict:
            prio += len(tag_names)
            continue
        for tag in tag_names:
            prio += 1
            node = ns_dict.get(tag)
            if not node:
                continue
            units_dict = node.get("units") or {}
            chosen_entries = None
            for uk in preferred_units:
                if uk in units_dict and units_dict[uk]:
                    chosen_entries = units_dict[uk]
                    break
            if not chosen_entries:
                continue
            tag_by_yr = {}
            for e in chosen_entries:
                form = str(e.get("form") or "")
                if form not in ("10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A"):
                    continue
                val = safe_float(e.get("val"))
                if val is None:
                    continue
                end_s = str(e.get("end") or "")
                if len(end_s) < 4 or not end_s[:4].isdigit():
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
                prev_t = tag_by_yr.get(yr)
                if prev_t is None or filed >= prev_t[1]:
                    tag_by_yr[yr] = (val, filed)
            # Fusionne les années manquantes sans écraser les années déjà couvertes par un tag plus prioritaire
            for yr, (val, filed) in tag_by_yr.items():
                if yr not in by_year:
                    by_year[yr] = (val, filed, prio)
    if not by_year:
        return {}
    yrs_sorted = sorted(by_year.keys())[-max_years:]
    return {yr: by_year[yr][0] for yr in yrs_sorted}


def fetch_sec_edgar_deep_quant(ysym, fin_currency="USD"):
    """Extrait jusqu'à 11 exercices annuels complets (CA, Marges, FCF, SBC, Cash, Dette, Capitaux, Actions, Employés) depuis SEC EDGAR."""
    cik, facts = _get_sec_companyfacts(ysym)
    if not facts:
        return None, None

    curr = (fin_currency or "USD").upper()
    if curr in ("GBP", "GBp", "GBX"):
        curr = "GBP"
    money_units = [curr, "USD", "EUR", "DKK", "CHF", "CAD", "JPY", "GBP"]
    eps_units = [f"{curr}/shares", "USD/shares", "EUR/shares", "DKK/shares", "GBP/shares", "CAD/shares"]
    gaap_ifrs = ("us-gaap", "ifrs-full")

    rev_s = _extract_sec_annual_series(facts, gaap_ifrs, [
        "RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
        "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueGoodsNet", "Revenue"
    ], money_units, True)
    gp_s = _extract_sec_annual_series(facts, gaap_ifrs, ["GrossProfit"], money_units, True)
    cor_s = _extract_sec_annual_series(facts, gaap_ifrs, ["CostOfGoodsAndServicesSold", "CostOfRevenue", "CostOfSales"], money_units, True)
    op_s = _extract_sec_annual_series(facts, gaap_ifrs, ["OperatingIncomeLoss", "ProfitLossFromOperatingActivities"], money_units, True)
    ni_s = _extract_sec_annual_series(facts, gaap_ifrs, ["NetIncomeLoss", "ProfitLoss", "ProfitLossAttributableToOwnersOfParent"], money_units, True)
    eps_s = _extract_sec_annual_series(facts, gaap_ifrs, ["EarningsPerShareDiluted", "DilutedEarningsLossPerShare", "EarningsPerShareBasic", "BasicEarningsLossPerShare"], eps_units, True)
    ocf_s = _extract_sec_annual_series(facts, gaap_ifrs, ["NetCashProvidedByUsedInOperatingActivities", "CashFlowsFromUsedInOperatingActivities"], money_units, True)
    capex_s = _extract_sec_annual_series(facts, gaap_ifrs, [
        "PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
        "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
        "PaymentsToAcquirePropertyPlantAndEquipmentAndIntangibleAssets"
    ], money_units, True)
    sbc_s = _extract_sec_annual_series(facts, gaap_ifrs, [
        "ShareBasedCompensation", "AllocatedShareBasedCompensationExpense",
        "ExpenseFromSharebasedPaymentTransactionsWithEmployees"
    ], money_units, True)
    da_s = _extract_sec_annual_series(facts, gaap_ifrs, [
        "DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
        "Depreciation", "DepreciationAndAmortisationExpense"
    ], money_units, True)
    pretax_s = _extract_sec_annual_series(facts, gaap_ifrs, [
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
        "ProfitLossBeforeTax"
    ], money_units, True)
    tax_s = _extract_sec_annual_series(facts, gaap_ifrs, ["IncomeTaxExpenseBenefit", "IncomeTaxExpenseContinuingOperations"], money_units, True)
    int_s = _extract_sec_annual_series(facts, gaap_ifrs, ["InterestExpense", "InterestExpenseDebt", "FinanceCosts"], money_units, True)
    cash_s = _extract_sec_annual_series(facts, gaap_ifrs, [
        "CashCashEquivalentsAndShortTermInvestments", "CashAndCashEquivalentsAtCarryingValue",
        "CashAndCashEquivalents"
    ], money_units, False)
    st_inv_s = _extract_sec_annual_series(facts, gaap_ifrs, ["ShortTermInvestments", "MarketableSecuritiesCurrent"], money_units, False)
    lt_debt_s = _extract_sec_annual_series(facts, gaap_ifrs, [
        "LongTermDebtAndCapitalLeaseObligations", "LongTermDebtNoncurrent", "LongTermDebt", "NoncurrentFinancialLiabilities"
    ], money_units, False)
    st_debt_s = _extract_sec_annual_series(facts, gaap_ifrs, [
        "LongTermDebtCurrent", "ShortTermBorrowings", "DebtCurrent", "CurrentPortionOfLongtermBorrowings"
    ], money_units, False)
    eq_s = _extract_sec_annual_series(facts, gaap_ifrs, [
        "StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        "Equity", "EquityAttributableToOwnersOfParent"
    ], money_units, False)
    assets_s = _extract_sec_annual_series(facts, gaap_ifrs, ["Assets"], money_units, False)
    cur_liab_s = _extract_sec_annual_series(facts, gaap_ifrs, ["LiabilitiesCurrent", "CurrentLiabilities"], money_units, False)
    sh_s = _extract_sec_annual_series(facts, ("us-gaap", "ifrs-full", "dei"), [
        "WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic",
        "CommonStockSharesOutstanding", "EntityCommonStockSharesOutstanding"
    ], ["shares"], True)
    if not sh_s:
        sh_s = _extract_sec_annual_series(facts, ("dei", "us-gaap"), ["EntityCommonStockSharesOutstanding", "CommonStockSharesOutstanding"], ["shares"], False)
    emp_s = _extract_sec_annual_series(facts, ("dei", "us-gaap", "ifrs-full"), ["EntityNumberOfEmployees", "NumberOfEmployees"], ["pure", "employees", "persons"], False)
    div_paid_s = _extract_sec_annual_series(facts, gaap_ifrs, [
        "PaymentsOfDividendsCommonStock", "PaymentsOfDividends", "PaymentsOfOrdinaryDividends",
        "DividendsPaid", "DividendsPaidClassifiedAsFinancingActivities"
    ], money_units, True)
    bb_s = _extract_sec_annual_series(facts, gaap_ifrs, [
        "PaymentsForRepurchaseOfCommonStock", "StockRepurchasedDuringPeriodValue",
        "PaymentsForRepurchaseOfEquity", "TreasuryStockValueAcquiredCostMethod",
        "PaymentsToAcquireOrRedeemEntitysShares"
    ], money_units, True)
    iss_s = _extract_sec_annual_series(facts, gaap_ifrs, [
        "ProceedsFromIssuanceOfCommonStock", "ProceedsFromStockOptionsExercised",
        "ProceedsFromIssuanceOfSharesUnderIncentiveAndShareBasedCompensationPlansIncludingStockOptions",
        "ProceedsFromIssuingShares"
    ], money_units, True)
    d_rep_s = _extract_sec_annual_series(facts, gaap_ifrs, [
        "RepaymentsOfLongTermDebt", "RepaymentsOfDebt", "RepaymentsOfBorrowingsClassifiedAsFinancingActivities"
    ], money_units, True)
    d_iss_s = _extract_sec_annual_series(facts, gaap_ifrs, [
        "ProceedsFromIssuanceOfLongTermDebt", "ProceedsFromDebtNetOfIssuanceCosts",
        "ProceedsFromBorrowingsClassifiedAsFinancingActivities"
    ], money_units, True)

    all_yrs = sorted(set(rev_s.keys()) | set(ni_s.keys()) | set(ocf_s.keys()) | set(sh_s.keys()))[-11:]
    if not all_yrs:
        return None, None

    records = {}
    for yr in all_yrs:
        rev = rev_s.get(yr)
        gp = gp_s.get(yr)
        if gp is None and rev is not None and cor_s.get(yr) is not None:
            gp = rev - abs(cor_s[yr])
        op = op_s.get(yr)
        ni = ni_s.get(yr)
        da = da_s.get(yr)
        ebitda = (op + abs(da)) if (op is not None and da is not None) else None
        ocf = ocf_s.get(yr)
        capex = abs(capex_s[yr]) if capex_s.get(yr) is not None else None
        fcf = (ocf - capex) if (ocf is not None and capex is not None) else None
        sbc = abs(sbc_s[yr]) if sbc_s.get(yr) is not None else None
        cash = cash_s.get(yr)
        if cash is not None and st_inv_s.get(yr) is not None and "CashCashEquivalentsAndShortTermInvestments" not in (facts.get("facts", {}).get("us-gaap") or {}):
            cash = cash + st_inv_s[yr]
        debt = None
        if lt_debt_s.get(yr) is not None or st_debt_s.get(yr) is not None:
            debt = (lt_debt_s.get(yr) or 0.0) + (st_debt_s.get(yr) or 0.0)
        sh = sh_s.get(yr)
        eps = eps_s.get(yr)
        if eps is None and ni is not None and sh and sh > 0:
            eps = ni / sh
        records[yr] = {
            "rev": rev, "gp": gp, "op_inc": op, "ebit": op, "ebitda": ebitda,
            "ni": ni, "eps": eps, "ocf": ocf, "capex": capex, "fcf": fcf, "sbc": sbc,
            "pretax": pretax_s.get(yr), "tax": tax_s.get(yr),
            "int_exp": abs(int_s[yr]) if int_s.get(yr) is not None else None,
            "cash": cash, "debt": debt, "net_debt": (debt - cash) if (debt is not None and cash is not None) else None,
            "equity": eq_s.get(yr), "inv_cap": None,
            "assets": assets_s.get(yr), "curr_liab": cur_liab_s.get(yr),
            "shares": sh, "yr_price": None,
            "employees": emp_s.get(yr),
            "div_paid": abs(div_paid_s[yr]) if div_paid_s.get(yr) is not None else None,
            "buyback": abs(bb_s[yr]) if bb_s.get(yr) is not None else None,
            "issuance": abs(iss_s[yr]) if iss_s.get(yr) is not None else None,
            "net_buyback": (abs(bb_s.get(yr) or 0.0) - abs(iss_s.get(yr) or 0.0)) if (bb_s.get(yr) is not None or iss_s.get(yr) is not None) else None,
            "debt_repay": (abs(d_rep_s.get(yr) or 0.0) - abs(d_iss_s.get(yr) or 0.0)) if (d_rep_s.get(yr) is not None or d_iss_s.get(yr) is not None) else None,
        }
    return records, f"SEC EDGAR (CIK {cik})"


def fetch_fmp_deep_quant(ysym):
    """Optionnel : jusqu'à 10 ans de fondamentaux IFRS via FMP (FMP_API_KEY) pour valeurs hors-US."""
    api_key = os.environ.get("FMP_API_KEY", "").strip()
    if not api_key or not ysym or _API_QUOTA["fmp"] >= 195:
        return None
    try:
        _API_QUOTA["fmp"] += 3
        inc = _http_get_json_custom(f"https://financialmodelingprep.com/api/v3/income-statement/{urllib.parse.quote(ysym)}?limit=10&apikey={urllib.parse.quote(api_key)}", timeout=8)
        bs = _http_get_json_custom(f"https://financialmodelingprep.com/api/v3/balance-sheet-statement/{urllib.parse.quote(ysym)}?limit=10&apikey={urllib.parse.quote(api_key)}", timeout=8)
        cf = _http_get_json_custom(f"https://financialmodelingprep.com/api/v3/cash-flow-statement/{urllib.parse.quote(ysym)}?limit=10&apikey={urllib.parse.quote(api_key)}", timeout=8)
        if not isinstance(inc, list) or not inc:
            return None
        bs_map = {str(r.get("calendarYear") or str(r.get("date") or "")[:4]): r for r in (bs if isinstance(bs, list) else [])}
        cf_map = {str(r.get("calendarYear") or str(r.get("date") or "")[:4]): r for r in (cf if isinstance(cf, list) else [])}
        records = {}
        for r in inc:
            yr = str(r.get("calendarYear") or str(r.get("date") or "")[:4])
            if not yr.isdigit():
                continue
            b = bs_map.get(yr, {})
            c = cf_map.get(yr, {})
            ocf = safe_float(c.get("operatingCashFlow"))
            capex = safe_float(c.get("capitalExpenditure"))
            if ocf is not None and capex is not None:
                fcf = ocf - abs(capex)
            else:
                fcf = safe_float(c.get("freeCashFlow"))
            records[yr] = {
                "rev": safe_float(r.get("revenue")),
                "gp": safe_float(r.get("grossProfit")),
                "op_inc": safe_float(r.get("operatingIncome")),
                "ebit": safe_float(r.get("operatingIncome")),
                "ebitda": safe_float(r.get("ebitda")),
                "ni": safe_float(r.get("netIncome")),
                "eps": safe_float(r.get("epsdiluted")) or safe_float(r.get("eps")),
                "ocf": ocf,
                "capex": abs(capex) if capex is not None else None,
                "fcf": fcf,
                "sbc": abs(safe_float(c.get("stockBasedCompensation"))) if safe_float(c.get("stockBasedCompensation")) is not None else None,
                "pretax": safe_float(r.get("incomeBeforeTax")),
                "tax": safe_float(r.get("incomeTaxExpense")),
                "int_exp": abs(safe_float(r.get("interestExpense"))) if safe_float(r.get("interestExpense")) is not None else None,
                "cash": safe_float(b.get("cashAndShortTermInvestments")) or safe_float(b.get("cashAndCashEquivalents")),
                "debt": safe_float(b.get("totalDebt")),
                "net_debt": safe_float(b.get("netDebt")),
                "equity": safe_float(b.get("totalStockholdersEquity")),
                "inv_cap": None,
                "assets": safe_float(b.get("totalAssets")),
                "curr_liab": safe_float(b.get("totalCurrentLiabilities")),
                "shares": safe_float(r.get("weightedAverageShsOutDil")) or safe_float(r.get("weightedAverageShsOut")),
                "yr_price": None,
                "employees": None,
                "div_paid": abs(safe_float(c.get("dividendsPaid"))) if safe_float(c.get("dividendsPaid")) is not None else None,
                "buyback": abs(safe_float(c.get("commonStockRepurchased"))) if safe_float(c.get("commonStockRepurchased")) is not None else None,
                "issuance": abs(safe_float(c.get("commonStockIssued"))) if safe_float(c.get("commonStockIssued")) is not None else None,
                "net_buyback": (abs(safe_float(c.get("commonStockRepurchased")) or 0.0) - abs(safe_float(c.get("commonStockIssued")) or 0.0)) if (safe_float(c.get("commonStockRepurchased")) is not None or safe_float(c.get("commonStockIssued")) is not None) else None,
                "debt_repay": (-safe_float(c.get("debtRepayment"))) if safe_float(c.get("debtRepayment")) is not None else None,
            }
        return records if records else None
    except Exception:
        return None


def _fy_label_to_year(fy_lbl):
    """Convertit 'FY21' ou '2021' en année 4 chiffres string ('2021')."""
    s = str(fy_lbl or "").strip().upper()
    if s.startswith("FY"):
        s = s[2:]
    if len(s) == 4 and s.isdigit():
        return s
    if len(s) == 2 and s.isdigit():
        n = int(s)
        return str(2000 + n if n < 80 else 1900 + n)
    return None


def _unpack_existing_quant_records(existing_quant, target_fin_curr):
    """Reconstruit des records annuels + ratios pré-calculés depuis existing_quant (cumul inter-runs)."""
    if not existing_quant or not isinstance(existing_quant, dict):
        return {}, {}
    ex_curr = str(existing_quant.get("fin_currency") or "").strip().upper()
    t_curr = str(target_fin_curr or "").strip().upper()
    if ex_curr and t_curr and ex_curr != t_curr:
        return {}, {}
    yrs = existing_quant.get("years") or []
    if not isinstance(yrs, list) or not yrs:
        return {}, {}

    def _get(key, i):
        arr = existing_quant.get(key)
        if isinstance(arr, list) and i < len(arr):
            return safe_float(arr[i])
        return None

    recs = {}
    cached_ratios = {}
    for i, fy_lbl in enumerate(yrs):
        yr = _fy_label_to_year(fy_lbl)
        if not yr:
            continue
        rev_m = _get("revenue_m", i)
        ni_m = _get("net_income_m", i)
        fcf_m = _get("fcf_m", i)
        cash_m = _get("cash_m", i)
        debt_m = _get("debt_m", i)
        sh_m = _get("shares_m", i)
        emp_k = _get("employees_k", i)
        eps = _get("eps", i)
        if any(x is not None for x in (rev_m, ni_m, fcf_m, eps, cash_m, debt_m, sh_m)):
            recs[yr] = {
                "rev": rev_m * 1e6 if rev_m is not None else None,
                "gp": None, "op_inc": None, "ebit": None, "ebitda": None,
                "ni": ni_m * 1e6 if ni_m is not None else None,
                "eps": eps,
                "ocf": None, "capex": None,
                "fcf": fcf_m * 1e6 if fcf_m is not None else None,
                "sbc": None, "pretax": None, "tax": None, "int_exp": None,
                "cash": cash_m * 1e6 if cash_m is not None else None,
                "debt": debt_m * 1e6 if debt_m is not None else None,
                "net_debt": ((debt_m - cash_m) * 1e6) if (debt_m is not None and cash_m is not None) else None,
                "equity": None, "inv_cap": None, "assets": None, "curr_liab": None,
                "shares": sh_m * 1e6 if (sh_m is not None and sh_m > 0) else None,
                "yr_price": None,
                "employees": emp_k * 1000.0 if (emp_k is not None and emp_k > 0) else None,
            }
            cached_ratios[yr] = {
                "gm": _get("gross_margin", i),
                "om": _get("op_margin", i),
                "nm": _get("net_margin", i),
                "fm": _get("fcf_margin", i),
                "roe": _get("roe", i),
                "roic": _get("roic", i),
                "roce": _get("roce", i),
                "wacc": _get("wacc", i),
                "spread": _get("roic_minus_wacc", i),
                "capex_ocf": _get("capex_ocf", i),
                "sbc_fcf": _get("sbc_fcf", i),
                "nd_ebitda": _get("net_debt_ebitda", i),
            }
    return recs, cached_ratios


def fetch_yahoo_timeseries_deep_quant(ysym, max_years=10):
    """Récupère les séries annuelles étendues (souvent 5 à 6+ ex.) via Yahoo fundamentals-timeseries (gratuit, sans clé)."""
    if not ysym:
        return None
    ts_types = [
        "annualTotalRevenue", "annualOperatingRevenue", "annualGrossProfit",
        "annualOperatingIncome", "annualEBIT", "annualNormalizedEBITDA",
        "annualNetIncome", "annualNetIncomeCommonStockholders", "annualDilutedEPS",
        "annualOperatingCashFlow", "annualCapitalExpenditure", "annualFreeCashFlow",
        "annualStockBasedCompensation", "annualPretaxIncome", "annualTaxProvision",
        "annualInterestExpense", "annualCashCashEquivalentsAndShortTermInvestments",
        "annualCashAndCashEquivalents", "annualTotalDebt", "annualNetDebt",
        "annualStockholdersEquity", "annualInvestedCapital", "annualTotalAssets",
        "annualCurrentLiabilities", "annualDilutedAverageShares", "annualOrdinarySharesNumber",
        "annualRepurchaseOfCapitalStock", "annualCashDividendsPaid",
    ]
    now_ts = int(time.time())
    start_ts = now_ts - int(11 * 365.25 * 86400)
    field_map = {
        "annualTotalRevenue": "rev", "annualOperatingRevenue": "rev",
        "annualGrossProfit": "gp", "annualOperatingIncome": "op_inc",
        "annualEBIT": "ebit", "annualNormalizedEBITDA": "ebitda",
        "annualNetIncome": "ni", "annualNetIncomeCommonStockholders": "ni",
        "annualDilutedEPS": "eps", "annualOperatingCashFlow": "ocf",
        "annualCapitalExpenditure": "capex", "annualFreeCashFlow": "fcf",
        "annualStockBasedCompensation": "sbc", "annualPretaxIncome": "pretax",
        "annualTaxProvision": "tax", "annualInterestExpense": "int_exp",
        "annualCashCashEquivalentsAndShortTermInvestments": "cash",
        "annualCashAndCashEquivalents": "cash",
        "annualTotalDebt": "debt", "annualNetDebt": "net_debt",
        "annualStockholdersEquity": "equity", "annualInvestedCapital": "inv_cap",
        "annualTotalAssets": "assets", "annualCurrentLiabilities": "curr_liab",
        "annualDilutedAverageShares": "shares", "annualOrdinarySharesNumber": "shares",
        "annualRepurchaseOfCapitalStock": "buyback",
        "annualCashDividendsPaid": "div_paid",
    }
    raw_by_yr = {}
    for chunk in (ts_types[:14], ts_types[14:]):
        url = (
            f"https://query1.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/"
            f"{urllib.parse.quote(ysym)}?lang=en-US&region=US&symbol={urllib.parse.quote(ysym)}"
            f"&period1={start_ts}&period2={now_ts}&type={','.join(chunk)}"
        )
        try:
            data = _http_get_json_custom(url, headers=HTTP_HEADERS, timeout=8)
            results = (data.get("timeseries") or {}).get("result") or []
            for block in results:
                meta_types = (block.get("meta") or {}).get("type") or []
                for tname in meta_types:
                    if tname not in field_map:
                        continue
                    entries = block.get(tname) or []
                    fk = field_map[tname]
                    for ent in entries:
                        as_of = str(ent.get("asOfDate") or "")
                        if len(as_of) < 4 or not as_of[:4].isdigit():
                            continue
                        raw_v = ent.get("reportedValue")
                        v = safe_float(raw_v.get("raw") if isinstance(raw_v, dict) else raw_v)
                        if v is None:
                            continue
                        if fk in ("capex", "sbc", "int_exp", "buyback", "div_paid"):
                            v = abs(v)
                        yr = as_of[:4]
                        rec = raw_by_yr.setdefault(yr, {})
                        if rec.get(fk) is None:
                            rec[fk] = v
        except Exception:
            continue
    if not raw_by_yr:
        return None
    yrs_sorted = sorted(raw_by_yr.keys())[-max_years:]
    out = {}
    for yr in yrs_sorted:
        r = raw_by_yr[yr]
        if r.get("rev") is None and r.get("ni") is None and r.get("ocf") is None:
            continue
        ocf, cap = r.get("ocf"), r.get("capex")
        if ocf is not None and cap is not None:
            r["fcf"] = ocf - abs(cap)
        if r.get("ebit") is None and r.get("op_inc") is not None:
            r["ebit"] = r["op_inc"]
        if r.get("net_debt") is None and (r.get("debt") is not None or r.get("cash") is not None):
            r["net_debt"] = (r.get("debt") or 0.0) - (r.get("cash") or 0.0)
        out[yr] = r
    return out if out else None


def _get_risk_free_rate(currency):
    global _RF_10Y_USD
    if _RF_10Y_USD is None:
        _RF_10Y_USD = 0.042
        try:
            h = yf.Ticker("^TNX").history(period="5d")
            if h is not None and not h.empty:
                v = safe_float(h["Close"].dropna().iloc[-1])
                if v and 0.5 <= v <= 12.0:
                    _RF_10Y_USD = v / 100.0
        except Exception:
            pass
    c = (currency or "USD").upper()
    rf_map = {
        "USD": _RF_10Y_USD, "EUR": 0.026, "GBP": 0.041, "CAD": 0.033,
        "CHF": 0.007, "JPY": 0.011, "DKK": 0.025, "SEK": 0.024,
        "NOK": 0.038, "AUD": 0.043, "HKD": 0.037, "SGD": 0.030,
        "KRW": 0.032, "BRL": 0.115, "AED": _RF_10Y_USD,
    }
    return rf_map.get(c, 0.035)


def build_deep_quant_payload(tk, ysym, info, yf_records, hist_close, consensus_data, existing_quant=None, is_pence=False, out_merged=None):
    """
    Assemble l'onglet Quantitatif complet (jusqu'à 11 exercices historiques + 2 années de prévisions analystes) :
      - Fusionne SEC EDGAR XBRL (US-GAAP + IFRS 20-F), Yahoo Finance annuel, FMP (si clé) et historique persistant
      - Calcule Marges (Brute, Opé., Nette, FCF), Retours sur capitaux (ROE, ROIC, ROCE),
        WACC & Spread (ROIC - WACC), Discipline Capital (CAPEX/OCF, SBC/FCF),
        Cash & Dette + Dette nette/EBITDA, Actions en circulation, Employés, et Métriques clés (1A/5A/10A/Futur).
    """
    fin_curr = str(info.get("financialCurrency") or info.get("currency") or "USD").strip()
    if fin_curr in ("GBp", "GBX"):
        fin_curr = "GBP"

    merged = {}
    sources = []
    sec_core_fields = {
        "rev", "gp", "op_inc", "ebit", "ni", "ocf", "capex", "fcf", "sbc",
        "pretax", "tax", "int_exp", "cash", "debt", "net_debt", "equity",
        "assets", "curr_liab", "div_paid", "buyback", "issuance", "net_buyback", "debt_repay"
    }

    # 0. Mémoire persistante des runs précédents (conserve les exercices archivés quand Yahoo glisse sa fenêtre de 4 ans)
    ex_recs, ex_ratios = _unpack_existing_quant_records(existing_quant, fin_curr)
    if ex_recs:
        for yr, rec in ex_recs.items():
            merged[yr] = dict(rec)

    # 1. Source profonde SEC EDGAR (10-11 ans XBRL pour US, 20-F européens & 40-F canadiens) — prioritaire & protégée
    sec_recs, sec_src = fetch_sec_edgar_deep_quant(ysym, fin_curr)
    sec_years_set = set(sec_recs.keys()) if sec_recs else set()
    if sec_recs:
        sources.append(sec_src)
        for yr, rec in sec_recs.items():
            cur = merged.setdefault(yr, {})
            for k, v in rec.items():
                if v is not None:
                    cur[k] = v

    # 2. Source universelle Yahoo Finance annuel (complète champs manquants + années récentes hors SEC)
    yf_years_set = set(yf_records.keys()) if yf_records else set()
    if yf_records:
        sources.append("Yahoo Finance")
        for yr, rec in yf_records.items():
            if yr not in merged:
                merged[yr] = dict(rec)
            else:
                cur = merged[yr]
                is_sec_yr = yr in sec_years_set
                for k, v in rec.items():
                    if v is None:
                        continue
                    # Protège les postes audités SEC (notamment CapEx PP&E pur vs acquisitions incluses par Yahoo)
                    if is_sec_yr and k in sec_core_fields and cur.get(k) is not None:
                        continue
                    cur[k] = v

    # 3. Complément gratuit Yahoo fundamentals-timeseries (souvent 5–6+ ex.) si < 8 exercices réels
    real_yrs_now = [y for y, r in merged.items() if str(y).isdigit() and (r.get("rev") is not None or r.get("ni") is not None or r.get("ocf") is not None)]
    if len(real_yrs_now) < 8:
        ts_recs = fetch_yahoo_timeseries_deep_quant(ysym, max_years=10)
        if ts_recs:
            added_ts = 0
            for yr, rec in ts_recs.items():
                if yr not in merged:
                    merged[yr] = dict(rec)
                    added_ts += 1
                else:
                    cur = merged[yr]
                    for k, v in rec.items():
                        if v is not None and cur.get(k) is None:
                            cur[k] = v
            if added_ts > 0 and "Yahoo TS" not in sources:
                sources.append("Yahoo TS")

    # 4. Complément optionnel FMP (si FMP_API_KEY configurée) dès que < 8 exercices réels (couvre aussi US à historique court)
    real_yrs_now = [y for y, r in merged.items() if str(y).isdigit() and (r.get("rev") is not None or r.get("ni") is not None or r.get("ocf") is not None)]
    if len(real_yrs_now) < 8:
        fmp_recs = fetch_fmp_deep_quant(ysym)
        if fmp_recs:
            sources.append("FMP (IFRS)")
            for yr, rec in fmp_recs.items():
                if yr not in merged:
                    merged[yr] = dict(rec)
                else:
                    cur = merged[yr]
                    is_sec_yr = yr in sec_years_set
                    for k, v in rec.items():
                        if v is None:
                            continue
                        if is_sec_yr and k in sec_core_fields and cur.get(k) is not None:
                            continue
                        if cur.get(k) is None:
                            cur[k] = v

    if ex_recs and any(yr not in sec_years_set and yr not in yf_years_set for yr in ex_recs.keys()):
        if "Archive PulseCap" not in sources:
            sources.append("Archive PulseCap")

    # 5. Injecte les employés actuels (info.fullTimeEmployees) sur le dernier exercice si absent
    cur_emp = safe_float(info.get("fullTimeEmployees"))
    if cur_emp and cur_emp > 0 and merged:
        last_yr_k = sorted(merged.keys())[-1]
        if merged[last_yr_k].get("employees") is None:
            merged[last_yr_k]["employees"] = cur_emp

    if isinstance(out_merged, dict):
        out_merged["records"] = merged
        out_merged["sources"] = list(sources)
        out_merged["fin_currency"] = fin_curr
        out_merged["sec_years"] = sec_years_set
        out_merged["yf_years"] = yf_years_set

    sorted_yrs = sorted([y for y in merged.keys() if str(y).isdigit()])[-11:]

    # Préparation paramètres WACC
    rf = _get_risk_free_rate(fin_curr)
    beta_raw = safe_float(info.get("beta"), 1.0)
    beta = max(0.45, min(2.2, beta_raw if (beta_raw is not None and beta_raw > 0) else 1.0))
    erp = 0.065 if fin_curr in ("HKD", "CNY", "KRW", "BRL", "AED") else 0.050
    ke = rf + beta * erp
    mcap_now = safe_float(info.get("marketCap"))

    q_years = []
    q_rev_m, q_ni_m, q_fcf_m, q_eps = [], [], [], []
    q_gm, q_om, q_nm, q_fcf_mgn = [], [], [], []
    q_roe, q_roic, q_roce = [], [], []
    q_wacc, q_spread = [], []
    q_capex_ocf, q_sbc_fcf = [], []
    q_cash_m, q_debt_m, q_nd_ebitda = [], [], []
    q_shares_m, q_emp_k = [], []

    for yr in sorted_yrs:
        r = merged[yr]
        fy_lbl = f"FY{yr[-2:]}"
        rev = r.get("rev")
        gp = r.get("gp")
        op = r.get("op_inc")
        ebit = r.get("ebit") if r.get("ebit") is not None else op
        ebitda = r.get("ebitda")
        ni = r.get("ni")
        eps = r.get("eps")
        ocf = r.get("ocf")
        capex = r.get("capex")
        if ocf is not None and capex is not None:
            fcf = ocf - abs(capex)
        else:
            fcf = r.get("fcf")
        sbc = r.get("sbc")
        cash = r.get("cash")
        debt = r.get("debt")
        net_debt = r.get("net_debt")
        if net_debt is None and (debt is not None or cash is not None):
            net_debt = (debt or 0.0) - (cash or 0.0)
        equity = r.get("equity")
        inv_cap = r.get("inv_cap")
        if inv_cap is None and equity is not None:
            inv_cap = equity + (debt or 0.0) - (cash or 0.0)
        assets = r.get("assets")
        curr_liab = r.get("curr_liab")
        cap_emp = (assets - curr_liab) if (assets is not None and curr_liab is not None) else None
        sh = r.get("shares")
        emp = r.get("employees")

        # Tax rate effectif
        tax_rate = 0.21
        pretax, tax = r.get("pretax"), r.get("tax")
        if pretax and pretax > 0 and tax is not None:
            tr = tax / pretax
            if 0.05 <= tr <= 0.42:
                tax_rate = tr

        # Marges (%)
        gm_v = round((gp / rev) * 100.0, 1) if (gp is not None and rev and rev > 0 and -100 <= (gp / rev) * 100 <= 100) else None
        om_v = round((op / rev) * 100.0, 1) if (op is not None and rev and rev > 0 and -150 <= (op / rev) * 100 <= 100) else None
        nm_v = round((ni / rev) * 100.0, 1) if (ni is not None and rev and rev > 0 and -150 <= (ni / rev) * 100 <= 100) else None
        fm_v = round((fcf / rev) * 100.0, 1) if (fcf is not None and rev and rev > 0 and -150 <= (fcf / rev) * 100 <= 120) else None

        # ROE, ROIC, ROCE (%)
        roe_v = round((ni / equity) * 100.0, 1) if (ni is not None and equity and equity > 0 and -120 <= (ni / equity) * 100 <= 250) else None
        roic_v = None
        if ebit is not None and inv_cap is not None and inv_cap > 0:
            rv = ((ebit * (1.0 - tax_rate)) / inv_cap) * 100.0
            if -100.0 <= rv <= 200.0:
                roic_v = round(rv, 1)
        roce_v = None
        if ebit is not None and cap_emp is not None and cap_emp > 0:
            rcv = (ebit / cap_emp) * 100.0
            if -100.0 <= rcv <= 200.0:
                roce_v = round(rcv, 1)

        # WACC (%) & ROIC - WACC (%)
        yr_price = r.get("yr_price")
        if yr_price is None and hist_close is not None and not hist_close.empty:
            try:
                yr_slice = hist_close[hist_close.index.year == int(yr)]
                if not yr_slice.empty:
                    yr_price = float(yr_slice.iloc[-1])
            except Exception:
                pass
        eq_val = (yr_price * sh) if (yr_price and yr_price > 0 and sh and sh > 0) else mcap_now
        d_val = max(0.0, debt or 0.0)
        int_exp = r.get("int_exp")
        kd = (int_exp / d_val) if (int_exp is not None and d_val > 0) else (rf + 0.015)
        kd = max(rf + 0.004, min(0.11, kd))
        wacc_v = None
        if eq_val and eq_val > 0:
            v_tot = eq_val + d_val
            w_raw = ((eq_val / v_tot) * ke + (d_val / v_tot) * kd * (1.0 - tax_rate)) * 100.0
            if 3.0 <= w_raw <= 22.0:
                wacc_v = round(w_raw, 1)
        spread_v = round(roic_v - wacc_v, 1) if (roic_v is not None and wacc_v is not None) else None

        # Discipline Capital : CAPEX/OCF (%) & SBC/FCF (%)
        cap_ocf_v = None
        if capex is not None and ocf is not None and ocf > 0:
            co = (abs(capex) / ocf) * 100.0
            if 0.0 <= co <= 300.0:
                cap_ocf_v = round(co, 1)
        sbc_fcf_v = None
        if sbc is not None and fcf is not None and fcf > 0:
            sf = (abs(sbc) / fcf) * 100.0
            if 0.0 <= sf <= 300.0:
                sbc_fcf_v = round(sf, 1)

        # Dette Nette / EBITDA
        nd_eb_v = None
        if net_debt is not None and ebitda is not None and ebitda > 0:
            rat = net_debt / ebitda
            if -15.0 <= rat <= 25.0:
                nd_eb_v = round(rat, 2)

        q_years.append(fy_lbl)
        q_rev_m.append(round(rev / 1e6, 1) if rev is not None else None)
        q_ni_m.append(round(ni / 1e6, 1) if ni is not None else None)
        q_fcf_m.append(round(fcf / 1e6, 1) if fcf is not None else None)
        q_eps.append(round(eps, 2) if eps is not None else None)
        er = ex_ratios.get(yr, {})
        q_gm.append(gm_v if gm_v is not None else er.get("gm"))
        q_om.append(om_v if om_v is not None else er.get("om"))
        q_nm.append(nm_v if nm_v is not None else er.get("nm"))
        q_fcf_mgn.append(fm_v if fm_v is not None else er.get("fm"))
        q_roe.append(roe_v if roe_v is not None else er.get("roe"))
        q_roic.append(roic_v if roic_v is not None else er.get("roic"))
        q_roce.append(roce_v if roce_v is not None else er.get("roce"))
        q_wacc.append(wacc_v if wacc_v is not None else er.get("wacc"))
        q_spread.append(spread_v if spread_v is not None else er.get("spread"))
        q_capex_ocf.append(cap_ocf_v if cap_ocf_v is not None else er.get("capex_ocf"))
        q_sbc_fcf.append(sbc_fcf_v if sbc_fcf_v is not None else er.get("sbc_fcf"))
        q_cash_m.append(round(cash / 1e6, 1) if cash is not None else None)
        q_debt_m.append(round(debt / 1e6, 1) if debt is not None else None)
        q_nd_ebitda.append(nd_eb_v if nd_eb_v is not None else er.get("nd_ebitda"))
        q_shares_m.append(round(sh / 1e6, 2) if (sh and sh > 0) else None)
        q_emp_k.append(round(emp / 1000.0, 2) if (emp and emp > 0) else None)

    # 5. Prévisions analystes (FY+1e, FY+2e) pour barres hachurées CA & Bénéfices + Futur CA/EPS
    est_years, est_rev_m, est_ni_m = [], [], []
    ca_future_pct, eps_future_pct = None, None
    last_hist_yr = int(sorted_yrs[-1]) if sorted_yrs else (datetime.now(timezone.utc).year - 1)
    shares_latest = safe_float(info.get("sharesOutstanding"))
    if not shares_latest:
        valid_sh = [s for s in q_shares_m if s is not None and s > 0]
        shares_latest = (valid_sh[-1] * 1e6) if valid_sh else None

    try:
        re_df = tk.revenue_estimate
        if re_df is not None and not re_df.empty:
            idx_l = {str(k).strip().lower(): k for k in re_df.index}
            rev_est_vals = []
            for key_e, yr_off in (("0y", 1), ("+1y", 2)):
                if key_e in idx_l:
                    row_e = re_df.loc[idx_l[key_e]]
                    avg_r = safe_float(row_e.get("avg"))
                    if avg_r and avg_r > 0:
                        est_years.append(f"FY{str(last_hist_yr + yr_off)[-2:]}e")
                        est_rev_m.append(round(avg_r / 1e6, 1))
                        rev_est_vals.append(avg_r)
                    if key_e == "0y":
                        gr_r = safe_float(row_e.get("growth"))
                        if gr_r is not None and -0.9 <= gr_r <= 3.0:
                            ca_future_pct = round(gr_r * 100.0, 2)
            if len(rev_est_vals) == 2 and rev_est_vals[0] > 0:
                last_r = next((v * 1e6 for v in reversed(q_rev_m) if v is not None and v > 0), None)
                if last_r and last_r > 0:
                    ca_future_pct = round((((rev_est_vals[1] / last_r) ** 0.5) - 1.0) * 100.0, 2)
    except Exception:
        pass

    if consensus_data and isinstance(consensus_data.get("eps"), list):
        c_eps = consensus_data["eps"]
        c_g = consensus_data.get("growth_pct") or []
        if shares_latest and shares_latest > 0:
            for idx_e in (1, 2):
                e_v = c_eps[idx_e] if idx_e < len(c_eps) else None
                est_ni_m.append(round((e_v * shares_latest) / 1e6, 1) if (e_v is not None) else None)
            if not est_years and any(v is not None for v in est_ni_m):
                est_years = [f"FY{str(last_hist_yr + 1)[-2:]}e", f"FY{str(last_hist_yr + 2)[-2:]}e"]
        g_valid = [g for g in c_g[1:] if g is not None]
        if g_valid:
            eps_future_pct = round(sum(g_valid) / len(g_valid), 2)

    # Détection & neutralisation des ruptures comptables sur le Chiffre d'affaires
    # (ex: reclassement Brut -> Net sur processeurs de paiement comme Adyen FY22 8,9Md -> FY23 1,9Md alors que le Résultat Net progresse)
    rev_reclass_note = None
    rev_break_idx = 0
    for idx_b in range(len(q_rev_m) - 2, -1, -1):
        r0, r1 = q_rev_m[idx_b], q_rev_m[idx_b + 1]
        if r0 is None or r1 is None or r0 <= 0 or r1 <= 0:
            continue
        ratio = r1 / r0
        ni0, ni1 = q_ni_m[idx_b], q_ni_m[idx_b + 1]
        om0, om1 = q_om[idx_b], q_om[idx_b + 1]
        is_gross_to_net = (
            ratio <= 0.42
            and (
                (ni0 is not None and ni1 is not None and ni0 > 0 and ni1 >= 0.65 * ni0)
                or (om0 is not None and om1 is not None and om0 > 0 and om1 >= om0 * 2.0)
            )
        )
        is_net_to_gross = (
            ratio >= 2.80
            and (
                (ni0 is not None and ni1 is not None and ni0 > 0 and 0.55 * ni0 <= ni1 <= 1.65 * ni0)
                and (om0 is not None and om1 is not None and om1 > 0 and om0 >= om1 * 2.1)
            )
        )
        if is_gross_to_net or is_net_to_gross:
            rev_break_idx = idx_b + 1
            excluded_yrs = ", ".join(q_years[:rev_break_idx])
            rev_reclass_note = f"{excluded_yrs} exclu(s) du CA (reclassement comptable brut/net)"
            for j_ex in range(rev_break_idx):
                q_rev_m[j_ex] = None
            break

    # Helpers Perf / CAGR / Moyennes 5A
    def calc_pc(arr):
        pos = [(i, v) for i, v in enumerate(arr) if v is not None and v > 0]
        if len(pos) < 2:
            return None, None
        i0, v0 = pos[0]
        i1, v1 = pos[-1]
        n = max(i1 - i0, 1)
        return round(((v1 - v0) / v0) * 100.0, 2), round((((v1 / v0) ** (1.0 / n)) - 1.0) * 100.0, 2)

    def calc_cagr_window(arr, span):
        valid = [(i, v) for i, v in enumerate(arr) if v is not None and v > 0]
        if len(valid) < 2:
            return None, None
        i_end, v_end = valid[-1]
        target_i = i_end - span
        if target_i < valid[0][0]:
            if span >= 5 and (i_end - valid[0][0]) < max(2, span - 3):
                return None, None
            i_start, v_start = valid[0]
        else:
            cand = min(valid[:-1], key=lambda pair: abs(pair[0] - target_i))
            i_start, v_start = cand
        n = i_end - i_start
        if n <= 0 or v_start <= 0:
            return None, None
        return round((((v_end / v_start) ** (1.0 / n)) - 1.0) * 100.0, 2), int(n)

    def avg_last_n(arr, n=5):
        vals = [v for v in arr[-n:] if v is not None]
        return round(sum(vals) / len(vals), 2) if vals else None

    def last_non_null(arr):
        for v in reversed(arr):
            if v is not None:
                return v
        return None

    rev_perf, rev_cagr = calc_pc(q_rev_m)
    ni_perf, ni_cagr = calc_pc(q_ni_m)
    fcf_perf, fcf_cagr = calc_pc(q_fcf_m)
    sh_perf, sh_cagr = calc_pc(q_shares_m)
    emp_perf, emp_cagr = calc_pc(q_emp_k)

    ca_1y_v, _ = calc_cagr_window(q_rev_m, 1)
    ca_5y_v, ca_5y_sp = calc_cagr_window(q_rev_m, 5)
    ca_10y_v, ca_10y_sp = calc_cagr_window(q_rev_m, 10)
    eps_1y_v, _ = calc_cagr_window(q_eps, 1)
    eps_5y_v, eps_5y_sp = calc_cagr_window(q_eps, 5)
    eps_10y_v, eps_10y_sp = calc_cagr_window(q_eps, 10)
    real_years_count = sum(1 for i in range(len(q_years)) if (q_rev_m[i] is not None or q_ni_m[i] is not None or q_fcf_m[i] is not None))

    key_metrics = {
        "ca_1y": ca_1y_v,
        "ca_5y": ca_5y_v,
        "ca_5y_span": ca_5y_sp,
        "ca_10y": ca_10y_v,
        "ca_10y_span": ca_10y_sp,
        "ca_future": ca_future_pct,
        "eps_1y": eps_1y_v,
        "eps_5y": eps_5y_v,
        "eps_5y_span": eps_5y_sp,
        "eps_10y": eps_10y_v,
        "eps_10y_span": eps_10y_sp,
        "eps_future": eps_future_pct,
        "gross_margin": last_non_null(q_gm),
        "op_margin": last_non_null(q_om),
        "net_margin": last_non_null(q_nm),
        "roe_5y": avg_last_n(q_roe, 5),
        "roic_5y": avg_last_n(q_roic, 5),
        "roce_5y": avg_last_n(q_roce, 5),
    }

    return {
        "years": q_years,
        "real_years_count": int(real_years_count),
        "fin_currency": fin_curr or None,
        "sources": sources,
        "revenue_m": q_rev_m,
        "net_income_m": q_ni_m,
        "fcf_m": q_fcf_m,
        "eps": q_eps,
        "est_years": est_years,
        "est_revenue_m": est_rev_m,
        "est_net_income_m": est_ni_m,
        "gross_margin": q_gm,
        "op_margin": q_om,
        "net_margin": q_nm,
        "fcf_margin": q_fcf_mgn,
        "roe": q_roe,
        "roic": q_roic,
        "roce": q_roce,
        "wacc": q_wacc,
        "roic_minus_wacc": q_spread,
        "capex_ocf": q_capex_ocf,
        "sbc_fcf": q_sbc_fcf,
        "cash_m": q_cash_m,
        "debt_m": q_debt_m,
        "net_debt_ebitda": q_nd_ebitda,
        "shares_m": q_shares_m,
        "employees_k": q_emp_k,
        "rev_perf": rev_perf, "rev_cagr": rev_cagr,
        "ni_perf": ni_perf, "ni_cagr": ni_cagr,
        "fcf_perf": fcf_perf, "fcf_cagr": fcf_cagr,
        "shares_perf": sh_perf, "shares_cagr": sh_cagr,
        "emp_perf": emp_perf, "emp_cagr": emp_cagr,
        "rev_reclass_note": rev_reclass_note,
        "key_metrics": key_metrics,
    }


def fetch_sec_edgar_buybacks(ysym):
    """Récupère les rachats d'actions exacts (XBRL) + budget restant autorisé depuis SEC EDGAR (100% gratuit)."""
    if not ysym or "." in ysym:
        return None
    cik, facts = _get_sec_companyfacts(ysym)
    if not cik or not facts:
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


def _extract_quarterly_mcap_and_buybacks(tk, ysym, hist_close, info, fin_curr="USD", is_pence=False):
    """
    Extrait l'historique trimestriel (jusqu'à 20 trimestres) Capitalisation vs Rachats nets d'actions
    (style graphique Adobe Capitalisation & Buybacks).
    Sources : SEC EDGAR XBRL 10-Q/10-K (US & 20-F) puis Yahoo Finance quarterly_cashflow en complément.
    """
    q_map = {}  # key: (year, quarter) -> {"mcap_m": ..., "net_bb_m": ..., "end": "YYYY-MM-DD"}
    up = (ysym or "").strip().upper()
    mcap_now = safe_float(info.get("marketCap"))
    shares_now = safe_float(info.get("sharesOutstanding"))
    trade_curr = str(info.get("currency") or fin_curr or "USD").strip()
    if trade_curr in ("GBp", "GBX"):
        trade_curr = "GBP"
    # Ratio éventuel fin_curr / trade_curr déduit du ratio mcap/price si devises différentes
    fx_fin_per_trade = 1.0

    def price_near(date_str):
        if hist_close is None or hist_close.empty or not date_str:
            return None
        try:
            ts = pd.Timestamp(date_str).tz_localize(None)
            idx_n = hist_close.index.tz_localize(None) if hist_close.index.tz is not None else hist_close.index
            mask = idx_n <= ts + pd.Timedelta(days=10)
            if mask.any():
                return safe_float(hist_close.iloc[np.where(mask)[0][-1]])
        except Exception:
            pass
        return None

    # 1. SEC EDGAR XBRL trimestriel (75-105 jours -> jusqu'à 20 trimestres!)
    cik, facts = _get_sec_companyfacts(ysym)
    if facts and isinstance(facts, dict):
        f_root = facts.get("facts") or {}
        money_units = [fin_curr.upper(), "USD", "EUR", "GBP", "CAD", "CHF", "DKK"]

        def extract_sec_quarterly(namespaces, tags, units_pref, is_dur=True):
            out = {}
            for ns in namespaces:
                ns_d = f_root.get(ns) or {}
                for tg in tags:
                    node = ns_d.get(tg)
                    if not node:
                        continue
                    ud = node.get("units") or {}
                    entries = None
                    for uk in units_pref:
                        if uk in ud and ud[uk]:
                            entries = ud[uk]
                            break
                    if not entries:
                        continue
                    for e in entries:
                        form = str(e.get("form") or "")
                        if form not in ("10-Q", "10-Q/A", "10-K", "10-K/A"):
                            continue
                        val = safe_float(e.get("val"))
                        end_s = str(e.get("end") or "")
                        if val is None or len(end_s) != 10:
                            continue
                        if is_dur:
                            start_s = str(e.get("start") or "")
                            if len(start_s) != 10:
                                continue
                            try:
                                days = (datetime.strptime(end_s, "%Y-%m-%d") - datetime.strptime(start_s, "%Y-%m-%d")).days
                                if days < 70 or days > 110:
                                    continue
                            except Exception:
                                continue
                        try:
                            dt = datetime.strptime(end_s, "%Y-%m-%d")
                            qk = (dt.year, (dt.month - 1) // 3 + 1)
                            filed = str(e.get("filed") or "")
                            prev = out.get(qk)
                            if prev is None or filed >= prev[2]:
                                out[qk] = (val, end_s, filed)
                        except Exception:
                            continue
                    if len(out) >= 4:
                        break
                if len(out) >= 4:
                    break
            return out

        q_bb = extract_sec_quarterly(("us-gaap", "ifrs-full"), [
            "PaymentsForRepurchaseOfCommonStock", "StockRepurchasedDuringPeriodValue",
            "PaymentsForRepurchaseOfEquity", "TreasuryStockValueAcquiredCostMethod"
        ], money_units, True)
        q_iss = extract_sec_quarterly(("us-gaap", "ifrs-full"), [
            "ProceedsFromIssuanceOfCommonStock", "ProceedsFromStockOptionsExercised"
        ], money_units, True)
        q_sh = extract_sec_quarterly(("us-gaap", "dei", "ifrs-full"), [
            "WeightedAverageNumberOfDilutedSharesOutstanding", "CommonStockSharesOutstanding",
            "EntityCommonStockSharesOutstanding"
        ], ["shares"], False)

        for qk in sorted(set(q_bb.keys()) | set(q_iss.keys()))[-20:]:
            bb_v = abs(q_bb[qk][0]) if qk in q_bb else 0.0
            iss_v = abs(q_iss[qk][0]) if qk in q_iss else 0.0
            end_s = q_bb[qk][1] if qk in q_bb else q_iss[qk][1]
            p_q = price_near(end_s)
            sh_q = q_sh[qk][0] if qk in q_sh else shares_now
            mcap_q = (p_q * sh_q * fx_fin_per_trade / 1e6) if (p_q and sh_q and sh_q > 0) else None
            q_map[qk] = {
                "mcap_m": round(mcap_q, 1) if mcap_q else None,
                "net_bb_m": round((bb_v - iss_v) / 1e6, 2),
            }

    # 2. Yahoo Finance quarterly_cashflow (complément mondial, sauf .SW/.AX qui sont semestriels)
    if tk is not None and not up.endswith((".SW", ".AX")):
        try:
            qcf = tk.quarterly_cashflow
            if qcf is not None and not qcf.empty:
                rep_r = find_row(qcf, ["Repurchase Of Capital Stock", "Common Stock Payments", "Repurchase Of Common Stock", "Purchase Of Treasury Stock"])
                iss_r = find_row(qcf, ["Issuance Of Capital Stock", "Common Stock Issuance"])
                net_r = find_row(qcf, ["Net Common Stock Issuance"])
                for col in sorted(list(qcf.columns)):
                    if not hasattr(col, "year"):
                        continue
                    qk = (col.year, (col.month - 1) // 3 + 1)
                    end_s = col.strftime("%Y-%m-%d")
                    rv = safe_float(rep_r.get(col)) if (rep_r is not None and col in rep_r.index) else None
                    iv = safe_float(iss_r.get(col)) if (iss_r is not None and col in iss_r.index) else None
                    nv = safe_float(net_r.get(col)) if (net_r is not None and col in net_r.index) else None
                    if nv is not None:
                        n_bb = -nv
                    elif rv is not None or iv is not None:
                        n_bb = abs(rv or 0.0) - abs(iv or 0.0)
                    else:
                        continue
                    p_q = price_near(end_s)
                    mcap_q = (p_q * shares_now / 1e6) if (p_q and shares_now and shares_now > 0) else None
                    if qk not in q_map:
                        q_map[qk] = {
                            "mcap_m": round(mcap_q, 1) if mcap_q else None,
                            "net_bb_m": round(n_bb / 1e6, 2),
                        }
        except Exception:
            pass

    if not q_map:
        return None
    keys_sorted = sorted(q_map.keys())[-20:]
    return {
        "labels": [f"Q{q}{str(y)[-2:]}" for (y, q) in keys_sorted],
        "mcap_m": [q_map[k]["mcap_m"] for k in keys_sorted],
        "net_buyback_m": [q_map[k]["net_bb_m"] for k in keys_sorted],
    }


def enrich_buybacks_multi_source(mic_ticker, ysym, name, buybacks, tk=None, info=None, yf_records=None, hist_close=None, is_pence=False, quant_meta=None):
    """
    Moteur complet Shareholder Returns & Yields (jusqu'à 11 exercices annuels + trimestriel) :
    Compile silencieusement SEC EDGAR XBRL (US + 20-F), Yahoo Finance annuel (.SW/.AX/global),
    FMP IFRS (optionnel) et EODHD (optionnel) pour produire des visuels de qualité institutionnelle.
    """
    info = info or {}
    zmeta = classify_buyback_zone(mic_ticker, ysym, name)
    zcode = zmeta["zone_code"]
    fin_curr = str(info.get("financialCurrency") or info.get("currency") or "USD").strip()
    if fin_curr in ("GBp", "GBX"):
        fin_curr = "GBP"

    merged = {}
    active_sources = []
    remaining_auth_m = None

    # 0. Réutilise directement les agrégats unifiés Quant (SEC 10-K/20-F/40-F + Yahoo + TS + FMP + Archive) si transmis
    qm_recs = (quant_meta or {}).get("records") if isinstance(quant_meta, dict) else None
    sec_years_bb = set((quant_meta or {}).get("sec_years") or set()) if isinstance(quant_meta, dict) else set()
    if qm_recs:
        for yr, rec in qm_recs.items():
            merged[yr] = dict(rec)
        for s_lbl in ((quant_meta or {}).get("sources") or []):
            if s_lbl not in active_sources:
                active_sources.append("SEC EDGAR (XBRL)" if "SEC EDGAR" in s_lbl else s_lbl)
        sec_recs = {yr: qm_recs[yr] for yr in sec_years_bb if yr in qm_recs}
    else:
        sec_recs, sec_src = fetch_sec_edgar_deep_quant(ysym, fin_curr)
        sec_years_bb = set(sec_recs.keys()) if sec_recs else set()
        if sec_recs:
            active_sources.append("SEC EDGAR (XBRL)")
            for yr, rec in sec_recs.items():
                merged[yr] = dict(rec)

    if zcode == "US":
        sec_bb = fetch_sec_edgar_buybacks(ysym)
        if sec_bb:
            remaining_auth_m = sec_bb.get("remaining_auth_m")
            if "SEC EDGAR (XBRL)" not in active_sources:
                active_sources.append("SEC EDGAR (XBRL)")
            for yr, rep_m in (sec_bb.get("rep_by_yr_m") or {}).items():
                cur = merged.setdefault(yr, {})
                if cur.get("buyback") is None:
                    cur["buyback"] = rep_m * 1e6
                if cur.get("net_buyback") is None:
                    cur["net_buyback"] = rep_m * 1e6 - abs(cur.get("issuance") or 0.0)

    # 2. FMP optionnel seulement si quant_meta non fourni et hors SEC (évite le double appel quota)
    if not qm_recs and not sec_recs and zcode in ("EU", "FR", "DE", "IT", "CH", "GB"):
        fmp_recs = fetch_fmp_deep_quant(ysym)
        if fmp_recs:
            active_sources.append("FMP (IFRS)")
            for yr, rec in fmp_recs.items():
                merged[yr] = dict(rec)

    # 3. EODHD optionnel pour marchés émergents
    if not sec_recs and zcode == "EM":
        eod = fetch_eodhd_buybacks(ysym)
        if eod:
            active_sources.append("EODHD")
            for yr, rep_m in (eod.get("rep_by_yr_m") or {}).items():
                cur = merged.setdefault(yr, {})
                cur["buyback"] = rep_m * 1e6
                cur["net_buyback"] = rep_m * 1e6

    # 4. Yahoo Finance annuel (ne remplace pas les flux audités SEC existants)
    if not qm_recs and yf_records:
        active_sources.append("Yahoo Finance")
        for yr, rec in yf_records.items():
            if yr not in merged:
                merged[yr] = dict(rec)
            else:
                cur = merged[yr]
                is_sec_yr = yr in sec_years_bb
                for k, v in rec.items():
                    if v is None:
                        continue
                    if is_sec_yr and cur.get(k) is not None and k in ("div_paid", "buyback", "issuance", "net_buyback", "debt_repay"):
                        continue
                    cur[k] = v

    sorted_yrs = sorted([y for y in merged.keys() if str(y).isdigit()])[-11:]
    mcap_now = safe_float(info.get("marketCap"))
    shares_now = safe_float(info.get("sharesOutstanding"))

    out_fy = []
    out_shares_m = []
    out_buyback_m = []
    out_net_bb_m = []
    out_div_paid_m = []
    out_debt_repay_m = []
    out_tot_ret_m = []
    out_tot_ret_debt_m = []
    out_mcap_m = []
    out_dy_pct = []
    out_bby_pct = []
    out_debty_pct = []
    out_sy_pct = []
    out_sy_debt_pct = []

    prev_debt = None
    for idx_y, yr in enumerate(sorted_yrs):
        r = merged[yr]
        fy_lbl = f"FY{yr[-2:]}"
        sh = r.get("shares") or shares_now
        sh_m = round(sh / 1e6, 2) if (sh and sh > 0) else None

        div_p = abs(r.get("div_paid") or 0.0)
        bb_g = abs(r.get("buyback") or 0.0)
        net_bb = r.get("net_buyback")
        if net_bb is None:
            net_bb = bb_g - abs(r.get("issuance") or 0.0)

        debt_rep = r.get("debt_repay")
        cur_debt = r.get("debt")
        if debt_rep is None and prev_debt is not None and cur_debt is not None:
            debt_rep = prev_debt - cur_debt
        if cur_debt is not None:
            prev_debt = cur_debt
        debt_rep = debt_rep or 0.0

        div_m = round(div_p / 1e6, 2)
        bb_m = round(bb_g / 1e6, 2)
        nbb_m = round(net_bb / 1e6, 2)
        drep_m = round(debt_rep / 1e6, 2)
        tot_m = round(div_m + nbb_m, 2)
        tot_d_m = round(div_m + nbb_m + drep_m, 2)

        # Capitalisation historique fin d'exercice
        yr_price = r.get("yr_price")
        if yr_price is None and hist_close is not None and not hist_close.empty:
            try:
                yr_sl = hist_close[hist_close.index.year == int(yr)]
                if not yr_sl.empty:
                    yr_price = float(yr_sl.iloc[-1])
            except Exception:
                pass
        mcap_yr_m = None
        if yr_price and yr_price > 0 and sh and sh > 0:
            mcap_yr_m = round((yr_price * sh) / 1e6, 1)
        elif idx_y == len(sorted_yrs) - 1 and mcap_now and mcap_now > 0:
            mcap_yr_m = round(mcap_now / 1e6, 1)

        # Shareholder Yields (%)
        dy_p = bby_p = debty_p = sy_p = syd_p = None
        if mcap_yr_m and mcap_yr_m > 0:
            dy_raw = (div_m / mcap_yr_m) * 100.0
            bby_raw = (nbb_m / mcap_yr_m) * 100.0
            dby_raw = (drep_m / mcap_yr_m) * 100.0
            if 0.0 <= dy_raw <= 30.0:
                dy_p = round(dy_raw, 2)
            if -35.0 <= bby_raw <= 35.0:
                bby_p = round(bby_raw, 2)
            if -35.0 <= dby_raw <= 35.0:
                debty_p = round(dby_raw, 2)
            if dy_p is not None or bby_p is not None:
                sy_p = round((dy_p or 0.0) + (bby_p or 0.0), 2)
                syd_p = round(sy_p + (debty_p or 0.0), 2)

        out_fy.append(fy_lbl)
        out_shares_m.append(sh_m)
        out_buyback_m.append(bb_m)
        out_net_bb_m.append(nbb_m)
        out_div_paid_m.append(div_m)
        out_debt_repay_m.append(drep_m)
        out_tot_ret_m.append(tot_m)
        out_tot_ret_debt_m.append(tot_d_m)
        out_mcap_m.append(mcap_yr_m)
        out_dy_pct.append(dy_p)
        out_bby_pct.append(bby_p)
        out_debty_pct.append(debty_p)
        out_sy_pct.append(sy_p)
        out_sy_debt_pct.append(syd_p)

    def calc_pc_series(arr):
        pos = [(i, v) for i, v in enumerate(arr) if v is not None and v > 0]
        if len(pos) < 2:
            return None, None
        i0, v0 = pos[0]
        i1, v1 = pos[-1]
        n = max(i1 - i0, 1)
        return round(((v1 - v0) / v0) * 100.0, 2), round((((v1 / v0) ** (1.0 / n)) - 1.0) * 100.0, 2)

    valid_sh = [s for s in out_shares_m if s is not None and s > 0]
    total_change_pct = (buybacks or {}).get("total_change_pct")
    annual_rate_pct = (buybacks or {}).get("annual_rate_pct")
    if len(valid_sh) >= 2:
        total_change_pct = round(((valid_sh[-1] - valid_sh[0]) / valid_sh[0]) * 100.0, 2)
        n_yrs = max(len(valid_sh) - 1, 1)
        annual_rate_pct = round((((valid_sh[-1] / valid_sh[0]) ** (1.0 / n_yrs)) - 1.0) * 100.0, 2)

    div_perf, div_cagr = calc_pc_series(out_div_paid_m)
    bb_perf, bb_cagr = calc_pc_series(out_net_bb_m)
    tot_perf, tot_cagr = calc_pc_series(out_tot_ret_m)
    mcap_perf, mcap_cagr = calc_pc_series(out_mcap_m)

    quarterly = _extract_quarterly_mcap_and_buybacks(tk, ysym, hist_close, info, fin_curr, is_pence)

    bb_out = dict(buybacks or {})
    bb_out.update({
        "years": out_fy,
        "fin_currency": fin_curr,
        "shares_m": out_shares_m,
        "buyback_m": out_buyback_m,
        "net_buyback_m": out_net_bb_m,
        "div_paid_m": out_div_paid_m,
        "debt_repay_m": out_debt_repay_m,
        "total_return_m": out_tot_ret_m,
        "total_return_with_debt_m": out_tot_ret_debt_m,
        "mcap_m": out_mcap_m,
        "div_yield_hist_pct": out_dy_pct,
        "bb_yield_hist_pct": out_bby_pct,
        "debt_yield_hist_pct": out_debty_pct,
        "shareholder_yield_pct": out_sy_pct,
        "shareholder_yield_with_debt_pct": out_sy_debt_pct,
        "quarterly": quarterly,
        "div_paid_perf": div_perf, "div_paid_cagr": div_cagr,
        "net_bb_perf": bb_perf, "net_bb_cagr": bb_cagr,
        "total_return_perf": tot_perf, "total_return_cagr": tot_cagr,
        "mcap_perf": mcap_perf, "mcap_cagr": mcap_cagr,
        "total_change_pct": total_change_pct,
        "annual_rate_pct": annual_rate_pct,
        "last_buyback_m": out_net_bb_m[-1] if out_net_bb_m else None,
        "remaining_auth_m": remaining_auth_m,
        "zone_code": zcode,
        "zone": zmeta["zone"],
        "flag": zmeta["flag"],
        "reliability": zmeta["reliability"],
        "sources": active_sources or [zmeta["primary_source"]],
    })
    return bb_out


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


def build_deep_valuation_payload(
    tk, ysym, info, quant_meta, base_valuation, hist_close, raw_daily,
    splits_series, dividends, consensus_data, fair_value_data, fx_map=None,
    trade_curr="USD", is_pence=False
):
    """
    PulseCap v4.6 — Moteur Valorisation profond (5 à 10 ans, 100% sources gratuites : SEC EDGAR XBRL + Yahoo Finance + FMP optionnel).
    Produit :
      - Métriques clés actuelles + médianes 10A : P/E, Forward P/E, PEG, P/FCF, PFG, P/OCF, P/S, P/B, EV/EBITDA, Dividend Yield
      - Séries bi-hebdomadaires continues (jusqu'à 10 ans, ~250 pts) : P/E, P/FCF, P/OCF, P/S, P/B (ajustées des splits & devises)
      - Historique EPS 10 ans ajusté des splits (barres dorées) + Perf & CAGR
      - Repères de valorisation (EPS / FCF / SPS : croissance 5A, multiple médian 10A, prix impliqué)
    """
    val = dict(base_valuation or {})
    scale = 0.01 if is_pence else 1.0
    t_curr = (trade_curr or str(info.get("currency") or "USD")).strip().upper()
    if t_curr in ("GBP", "GBX", "GBP"):
        t_curr = "GBP"
    if str(info.get("currency") or "").strip() in ("GBp", "GBX"):
        t_curr = "GBP"

    merged = (quant_meta or {}).get("records") or {}
    sec_years = (quant_meta or {}).get("sec_years") or set()
    yf_years = (quant_meta or {}).get("yf_years") or set()
    fin_curr = str((quant_meta or {}).get("fin_currency") or info.get("financialCurrency") or t_curr).strip().upper()
    if fin_curr in ("GBX",):
        fin_curr = "GBP"
    sources = list((quant_meta or {}).get("sources") or ["Yahoo Finance"])

    # Variation du jour (%)
    day_chg_pct = None
    try:
        if raw_daily is not None and len(raw_daily) >= 2:
            c_prev = float(raw_daily.iloc[-2])
            c_last = float(raw_daily.iloc[-1])
            if c_prev > 0 and c_last > 0:
                day_chg_pct = round(((c_last - c_prev) / c_prev) * 100.0, 2)
    except Exception:
        pass
    if day_chg_pct is None:
        rmp = safe_float(info.get("regularMarketChangePercent"))
        if rmp is not None:
            day_chg_pct = round(rmp * 100.0 if abs(rmp) < 0.5 else rmp, 2)

    # Cours actuel & Market Cap
    price_now = safe_float(info.get("currentPrice")) or safe_float(info.get("regularMarketPrice"))
    if price_now is not None:
        price_now *= scale
    elif hist_close is not None and not hist_close.empty:
        price_now = float(hist_close.iloc[-1])

    mcap_now = safe_float(info.get("marketCap"))
    shares_out_now = safe_float(info.get("sharesOutstanding"))
    # Nombre d'actions implicite aligné sur la capitalisation réelle (évite les décalages post-M&A / multi-classes / ADR)
    eff_shares_now = (mcap_now / price_now) if (mcap_now and mcap_now > 0 and price_now and price_now > 0) else shares_out_now
    if not shares_out_now or shares_out_now <= 0:
        shares_out_now = eff_shares_now

    # Facteur de conversion devise financière -> devise de cotation (fx_conv = pur FX, conv = calibré ADR par action)
    fx_conv = 1.0
    if fin_curr != t_curr and fx_map:
        fx_fin = fx_map.get(fin_curr)
        fx_trd = fx_map.get(t_curr)
        if fx_fin and fx_trd and fx_trd > 0:
            fx_conv = fx_fin / fx_trd
    conv = fx_conv

    # Préparation des séries annuelles par action ajustées des stock splits
    sorted_yrs = sorted([y for y in merged.keys() if str(y).isdigit()])[-11:]
    yr_anchors = {}  # yr_int -> dict(eps, fcf_ps, ocf_ps, sps, bvps, shares_adj)

    def _cum_split_after(yr_int):
        if splits_series is None or splits_series.empty:
            return 1.0
        try:
            cutoff = pd.Timestamp(year=yr_int, month=12, day=31)
            sub = splits_series[splits_series.index > cutoff]
            if sub.empty:
                return 1.0
            prod = float(np.prod(sub.values))
            return prod if (0.01 < prod < 500.0) else 1.0
        except Exception:
            return 1.0

    # Détermine un nombre d'actions de repli fiable pour les exercices historiques où shares est absent
    known_shares_by_yr = {}
    for yr in sorted_yrs:
        yr_i = int(yr)
        rec_k = merged[yr]
        sp_k = _cum_split_after(yr_i) if (yr in sec_years and yr not in yf_years) else 1.0
        sh_k = rec_k.get("shares")
        if sh_k and sh_k > 0:
            known_shares_by_yr[yr_i] = sh_k * sp_k
        elif rec_k.get("ni") is not None and rec_k.get("eps") is not None and abs(rec_k["eps"]) > 1e-6:
            inf_sh = (rec_k["ni"] / rec_k["eps"]) * sp_k
            if inf_sh > 1e4:
                known_shares_by_yr[yr_i] = inf_sh

    def _fallback_shares_for_yr(yr_i):
        if yr_i in known_shares_by_yr:
            return known_shares_by_yr[yr_i]
        if known_shares_by_yr:
            nearest_y = min(known_shares_by_yr.keys(), key=lambda yk: abs(yk - yr_i))
            return known_shares_by_yr[nearest_y]
        return shares_out_now if (shares_out_now and shares_out_now > 0) else None

    raw_last_eps_unconv = None
    for yr in sorted_yrs:
        yr_int = int(yr)
        rec = merged[yr]
        # Les données SEC pures (hors Yahoo) sont publiées au nombre d'actions historique : on les ajuste des splits ultérieurs
        sp_fac = _cum_split_after(yr_int) if (yr in sec_years and yr not in yf_years) else 1.0
        sh = rec.get("shares")
        sh_adj = (sh * sp_fac) if (sh and sh > 0) else _fallback_shares_for_yr(yr_int)

        eps = rec.get("eps")
        if eps is not None:
            eps_adj = eps / sp_fac
        elif rec.get("ni") is not None and sh_adj and sh_adj > 0:
            eps_adj = rec["ni"] / sh_adj
        else:
            eps_adj = None

        ocf = rec.get("ocf")
        if ocf is not None and rec.get("capex") is not None:
            fcf = ocf - abs(rec["capex"])
        else:
            fcf = rec.get("fcf")
        rev = rec.get("rev")
        eq = rec.get("equity")

        fcf_ps = (fcf / sh_adj) if (fcf is not None and sh_adj and sh_adj > 0) else None
        ocf_ps = (ocf / sh_adj) if (ocf is not None and sh_adj and sh_adj > 0) else None
        sps = (rev / sh_adj) if (rev is not None and sh_adj and sh_adj > 0) else None
        bvps = (eq / sh_adj) if (eq is not None and sh_adj and sh_adj > 0) else None

        if eps_adj is not None and eps_adj > 0:
            raw_last_eps_unconv = eps_adj

        yr_anchors[yr_int] = {
            "eps": eps_adj,
            "fcf_ps": fcf_ps,
            "ocf_ps": ocf_ps,
            "sps": sps,
            "bvps": bvps,
            "shares_adj": sh_adj,
        }

    # Calibration ADR / devise exotique (ex: TSMC coté USD mais publiant en TWD avec 1 ADR = 5 actions)
    info_eps_ttm = safe_float(info.get("trailingEps"))
    if info_eps_ttm is not None:
        info_eps_ttm *= scale
    if info_eps_ttm and info_eps_ttm > 0 and raw_last_eps_unconv and raw_last_eps_unconv > 0:
        est_conv = info_eps_ttm / raw_last_eps_unconv
        if fin_curr != t_curr and (conv == 1.0 or abs((raw_last_eps_unconv * conv) / info_eps_ttm - 1.0) > 0.35):
            if 0.0005 <= est_conv <= 500.0:
                conv = est_conv

    # Applique la conversion devise sur tous les points annuels
    for yr_int, a in yr_anchors.items():
        for k in ("eps", "fcf_ps", "ocf_ps", "sps", "bvps"):
            if a[k] is not None:
                a[k] = a[k] * conv

    # Points TTM courants (en devise de cotation)
    pe_cur = safe_float(info.get("trailingPE"))
    if pe_cur is not None and not (0 < pe_cur < 250):
        pe_cur = None
    fwd_pe_cur = safe_float(info.get("forwardPE"))
    if fwd_pe_cur is not None and not (0 < fwd_pe_cur < 250):
        fwd_pe_cur = None
    ps_cur = safe_float(info.get("priceToSalesTrailing12Months"))
    if ps_cur is not None and not (0 < ps_cur < 120):
        ps_cur = None
    pb_cur = safe_float(info.get("priceToBook"))
    if pb_cur is not None and not (0 < pb_cur < 150):
        pb_cur = None
    ev_eb_cur = safe_float(info.get("enterpriseToEbitda"))
    if ev_eb_cur is not None and not (0 < ev_eb_cur < 150):
        ev_eb_cur = None

    # FCF Standard TTM (OCF - |CapEx|, anti-distorsion Levered FCF Yahoo/SeekingAlpha) & OCF TTM par action
    fcf_ttm_raw, fcf_ttm_method = compute_standard_fcf_ttm(tk, info, merged_annual=merged, ysym=ysym)
    ocf_ttm_raw = safe_float(info.get("operatingCashflow"))
    rev_ttm_raw = safe_float(info.get("totalRevenue"))
    bvps_info = safe_float(info.get("bookValue"))
    if bvps_info is not None:
        bvps_info *= (scale if fin_curr == t_curr else conv)

    eps_ttm = info_eps_ttm if (info_eps_ttm and info_eps_ttm > 0) else None
    if eps_ttm is None and price_now and pe_cur and pe_cur > 0:
        eps_ttm = price_now / pe_cur

    # Aligné sur MarketCap / Standard FCF TTM (via eff_shares_now = mcap_now / price_now et fx_conv pur FX)
    denom_sh = eff_shares_now if (eff_shares_now and eff_shares_now > 0) else shares_out_now
    fcf_ps_ttm = (fcf_ttm_raw * fx_conv / denom_sh) if (fcf_ttm_raw is not None and denom_sh and denom_sh > 0) else None
    ocf_ps_ttm = (ocf_ttm_raw * fx_conv / denom_sh) if (ocf_ttm_raw is not None and denom_sh and denom_sh > 0) else None
    sps_ttm = (price_now / ps_cur) if (price_now and ps_cur and ps_cur > 0) else ((rev_ttm_raw * fx_conv / denom_sh) if (rev_ttm_raw is not None and denom_sh and denom_sh > 0) else None)
    bvps_ttm = (price_now / pb_cur) if (price_now and pb_cur and pb_cur > 0) else bvps_info

    # Complète depuis le dernier exercice annuel si TTM manquant
    if sorted_yrs:
        last_a = yr_anchors[int(sorted_yrs[-1])]
        if eps_ttm is None and last_a["eps"] and last_a["eps"] > 0:
            eps_ttm = last_a["eps"]
        if fcf_ps_ttm is None and last_a["fcf_ps"] and last_a["fcf_ps"] > 0:
            fcf_ps_ttm = last_a["fcf_ps"]
        if ocf_ps_ttm is None and last_a["ocf_ps"] and last_a["ocf_ps"] > 0:
            ocf_ps_ttm = last_a["ocf_ps"]
        if sps_ttm is None and last_a["sps"] and last_a["sps"] > 0:
            sps_ttm = last_a["sps"]
        if bvps_ttm is None and last_a["bvps"] and last_a["bvps"] > 0:
            bvps_ttm = last_a["bvps"]

    # Recalcule les multiples actuels manquants depuis price_now / TTM
    if pe_cur is None and price_now and eps_ttm and eps_ttm > 0:
        r = price_now / eps_ttm
        if 0 < r < 250:
            pe_cur = r
    pfcf_cur = None
    if price_now and fcf_ps_ttm and fcf_ps_ttm > 0:
        r = price_now / fcf_ps_ttm
        if 0 < r < 250:
            pfcf_cur = r
    elif val.get("pfcf_current"):
        pfcf_cur = val["pfcf_current"]

    pocf_cur = None
    if price_now and ocf_ps_ttm and ocf_ps_ttm > 0:
        r = price_now / ocf_ps_ttm
        if 0 < r < 200:
            pocf_cur = r

    if ps_cur is None and price_now and sps_ttm and sps_ttm > 0:
        r = price_now / sps_ttm
        if 0 < r < 120:
            ps_cur = r
    if pb_cur is None and price_now and bvps_ttm and bvps_ttm > 0:
        r = price_now / bvps_ttm
        if 0 < r < 150:
            pb_cur = r

    # ------------------------------------------------------------------
    # Séries bi-hebdomadaires continues (jusqu'à 10 ans) : P/E, P/FCF, P/OCF, P/S, P/B
    # ------------------------------------------------------------------
    ser_dates, ser_pe, ser_pfcf, ser_pocf, ser_ps, ser_pb = [], [], [], [], [], []
    if hist_close is not None and not hist_close.empty and len(hist_close) >= 12:
        try:
            hc = hist_close.copy()
            if hc.index.tz is not None:
                hc.index = hc.index.tz_localize(None)
            cutoff_10y = hc.index[-1] - pd.DateOffset(years=10)
            hc = hc[hc.index >= cutoff_10y]
            biwk = hc.resample("2W-FRI").last().dropna()
            if len(biwk) < 12:
                biwk = hc
            last_dt = biwk.index[-1]

            def _build_anchor_arrays(metric_key, ttm_val):
                pts = []
                for y_i in sorted(yr_anchors.keys()):
                    v = yr_anchors[y_i].get(metric_key)
                    if v is not None and np.isfinite(v):
                        pts.append((pd.Timestamp(year=y_i, month=12, day=31).value, float(v)))
                if ttm_val is not None and np.isfinite(ttm_val):
                    t_now_ns = last_dt.value
                    if not pts or t_now_ns > pts[-1][0] + 45 * 86400 * 10**9:
                        pts.append((t_now_ns, float(ttm_val)))
                    else:
                        pts[-1] = (t_now_ns, float(ttm_val))
                if not pts:
                    return None, None
                xs = np.array([p[0] for p in pts], dtype=float)
                ys = np.array([p[1] for p in pts], dtype=float)
                return xs, ys

            anchors_map = {
                "pe":   (_build_anchor_arrays("eps", eps_ttm), 250.0),
                "pfcf": (_build_anchor_arrays("fcf_ps", fcf_ps_ttm), 250.0),
                "pocf": (_build_anchor_arrays("ocf_ps", ocf_ps_ttm), 200.0),
                "ps":   (_build_anchor_arrays("sps", sps_ttm), 120.0),
                "pb":   (_build_anchor_arrays("bvps", bvps_ttm), 150.0),
            }
            out_lists = {"pe": ser_pe, "pfcf": ser_pfcf, "pocf": ser_pocf, "ps": ser_ps, "pb": ser_pb}
            one_yr_ns = 365.25 * 86400 * 10**9
            # Garantit au moins 5 ans d'historique continu même quand Yahoo ne fournit que 3-4 bilans annuels
            min_5y_ns = float((last_dt - pd.DateOffset(years=5)).value)

            # Taux de croissance annuel de secours (borné prudemment) pour rétro-projeter proprement jusqu'à 5 ans max si un historique financier < 5 ans
            fallback_g_map = {}
            for mk_g, (xs_g, ys_g) in [(k, v[0]) for k, v in anchors_map.items()]:
                g_m = 0.08
                if xs_g is not None and len(xs_g) >= 2:
                    pos_idx = [idx_p for idx_p in range(len(ys_g)) if ys_g[idx_p] > 0]
                    if len(pos_idx) >= 2:
                        i_a, i_b = pos_idx[0], pos_idx[-1]
                        dt_y = max(0.5, (xs_g[i_b] - xs_g[i_a]) / one_yr_ns)
                        g_raw = (ys_g[i_b] / ys_g[i_a]) ** (1.0 / dt_y) - 1.0
                        if np.isfinite(g_raw):
                            g_m = max(-0.10, min(0.28, float(g_raw)))
                fallback_g_map[mk_g] = g_m

            for dt_i, p_val in biwk.items():
                p_f = float(p_val)
                if not np.isfinite(p_f) or p_f <= 0:
                    continue
                ser_dates.append(dt_i.strftime("%Y-%m-%d"))
                t_ns = float(dt_i.value)
                for mk, ((xs, ys), cap) in anchors_map.items():
                    m_val = None
                    if xs is not None and len(xs) >= 1:
                        if t_ns >= xs[0]:
                            f_interp = float(np.interp(t_ns, xs, ys))
                        elif t_ns >= min(xs[0] - one_yr_ns, min_5y_ns):
                            # Rétro-projection douce depuis la 1ère ancre connue jusqu'à 5 ans max
                            dt_back_yrs = (xs[0] - t_ns) / one_yr_ns
                            base_y0 = float(ys[0])
                            f_interp = (base_y0 / ((1.0 + fallback_g_map[mk]) ** dt_back_yrs)) if base_y0 > 0 else -1.0
                        else:
                            f_interp = -1.0
                        if f_interp > 0:
                            rat = p_f / f_interp
                            if 0.05 < rat <= cap:
                                m_val = round(rat, 2)
                    out_lists[mk].append(m_val)
        except Exception as e:
            print(f"[VAL-SERIES] {ysym}: {e}")

    def _stats(arr, cur_v=None):
        clean = [v for v in arr if v is not None and np.isfinite(v) and v > 0]
        if cur_v is not None and np.isfinite(cur_v) and cur_v > 0 and not clean:
            clean = [cur_v]
        if not clean:
            return None, None, None
        return (
            round(float(np.median(clean)), 2),
            round(float(np.max(clean)), 2),
            round(float(np.min(clean)), 2),
        )

    pe_med10, pe_hi, pe_lo = _stats(ser_pe, pe_cur)
    pfcf_med10, pfcf_hi, pfcf_lo = _stats(ser_pfcf, pfcf_cur)
    pocf_med10, pocf_hi, pocf_lo = _stats(ser_pocf, pocf_cur)
    ps_med10, ps_hi, ps_lo = _stats(ser_ps, ps_cur)
    pb_med10, pb_hi, pb_lo = _stats(ser_pb, pb_cur)

    # Forward P/E médian sur 10 ans : cours fin d'année y / EPS réalisé l'année y+1
    fwd_pe_hist = []
    if hist_close is not None and not hist_close.empty:
        yr_keys = sorted(yr_anchors.keys())
        for idx_y in range(len(yr_keys) - 1):
            y0, y1 = yr_keys[idx_y], yr_keys[idx_y + 1]
            if y1 - y0 != 1:
                continue
            eps_next = yr_anchors[y1].get("eps")
            if not eps_next or eps_next <= 0:
                continue
            try:
                sl = hist_close[hist_close.index.year == y0]
                if not sl.empty:
                    p0 = float(sl.iloc[-1])
                    r = p0 / eps_next
                    if 1.0 < r < 220.0:
                        fwd_pe_hist.append(r)
            except Exception:
                pass
    if fwd_pe_cur is not None and 0 < fwd_pe_cur < 220:
        fwd_pe_hist.append(fwd_pe_cur)
    fwd_pe_med10 = round(float(np.median(fwd_pe_hist)), 2) if fwd_pe_hist else (round(pe_med10 * 0.88, 2) if pe_med10 else None)

    # Historique EPS 10 ans (pour histogramme Bénéfices / Action)
    eps_h_years, eps_h_vals = [], []
    for y_i in sorted(yr_anchors.keys())[-10:]:
        ev = yr_anchors[y_i].get("eps")
        if ev is not None and np.isfinite(ev):
            eps_h_years.append(f"FY{str(y_i)[-2:]}")
            eps_h_vals.append(round(float(ev), 2))

    def _perf_cagr_list(vals):
        pos = [(i, v) for i, v in enumerate(vals) if v is not None and v > 0]
        if len(pos) < 2:
            return None, None
        i0, v0 = pos[0]
        i1, v1 = pos[-1]
        span = max(1, i1 - i0)
        return round(((v1 - v0) / v0) * 100.0, 2), round((((v1 / v0) ** (1.0 / span)) - 1.0) * 100.0, 2)

    def _cagr_5y_from_anchors(key):
        pts = [(y_i, yr_anchors[y_i].get(key)) for y_i in sorted(yr_anchors.keys()) if yr_anchors[y_i].get(key) is not None and yr_anchors[y_i].get(key) > 0]
        if len(pts) < 2:
            return None
        y1, v1 = pts[-1]
        y0, v0 = min(pts[:-1], key=lambda p: abs((y1 - p[0]) - 5))
        span = max(1, y1 - y0)
        return round((((v1 / v0) ** (1.0 / span)) - 1.0) * 100.0, 2)

    eps_perf, eps_cagr_all = _perf_cagr_list(eps_h_vals)
    eps_cagr_5y = _cagr_5y_from_anchors("eps")
    fcf_cagr_5y = _cagr_5y_from_anchors("fcf_ps")
    sps_cagr_5y = _cagr_5y_from_anchors("sps")

    # PEG Ratio (Yahoo prioritaire, sinon P/E ÷ croissance EPS)
    peg_ratio = safe_float(info.get("trailingPegRatio")) or safe_float(info.get("pegRatio"))
    if peg_ratio is not None and not (0.05 <= peg_ratio <= 25.0):
        peg_ratio = None
    if peg_ratio is None and pe_cur and pe_cur > 0:
        g_eps_ref = None
        if consensus_data and isinstance(consensus_data.get("growth_pct"), list):
            gs = [g for g in consensus_data["growth_pct"][1:] if g is not None and g > 2.0]
            if gs:
                g_eps_ref = float(np.mean(gs))
        if g_eps_ref is None and eps_cagr_5y and eps_cagr_5y >= 2.0:
            g_eps_ref = eps_cagr_5y
        if g_eps_ref and g_eps_ref >= 2.0:
            p_calc = pe_cur / g_eps_ref
            if 0.05 <= p_calc <= 25.0:
                peg_ratio = p_calc

    # PFG Ratio (P/FCF ÷ CAGR FCF 5A)
    pfg_ratio = None
    if pfcf_cur and pfcf_cur > 0 and fcf_cagr_5y and fcf_cagr_5y >= 2.0:
        pfg_calc = pfcf_cur / fcf_cagr_5y
        if 0.05 <= pfg_calc <= 25.0:
            pfg_ratio = pfg_calc

    # Dividend Yield actuel & médiane 10 ans
    div_yield_cur = 0.0
    div_yield_med10 = 0.0
    if dividends and isinstance(dividends, dict):
        if dividends.get("current_yield_pct") is not None:
            div_yield_cur = round(float(dividends["current_yield_pct"]), 2)
        ay = [v for v in (dividends.get("annual_yield_pct") or [])[-10:] if v is not None and v >= 0]
        if ay:
            div_yield_med10 = round(float(np.median(ay)), 2)
    else:
        raw_dy = safe_float(info.get("dividendYield"), 0.0) or 0.0
        div_yield_cur = round(raw_dy * 100.0 if raw_dy < 0.25 else raw_dy, 2)
        div_yield_med10 = div_yield_cur

    # Repères de valorisation par multiples médians 10A (EPS / FCF / SPS)
    benchmarks = {
        "eps": {
            "growth_5y": eps_cagr_5y,
            "med_mult": pe_med10,
            "implied_price": round(eps_ttm * pe_med10, 2) if (eps_ttm and eps_ttm > 0 and pe_med10) else None,
        },
        "fcf": {
            "growth_5y": fcf_cagr_5y,
            "med_mult": pfcf_med10,
            "implied_price": round(fcf_ps_ttm * pfcf_med10, 2) if (fcf_ps_ttm and fcf_ps_ttm > 0 and pfcf_med10) else None,
        },
        "sps": {
            "growth_5y": sps_cagr_5y,
            "med_mult": ps_med10,
            "implied_price": round(sps_ttm * ps_med10, 2) if (sps_ttm and sps_ttm > 0 and ps_med10) else None,
        },
    }

    # Tableau annuel propre (jusqu'à 10 ans + Actuel, au moins 5 ans quand le cours existe)
    ann_years, ann_pe, ann_pfcf, ann_pocf, ann_ps, ann_pb = [], [], [], [], [], []
    if ser_dates:
        by_yr_idx = {}
        for idx_d, d_s in enumerate(ser_dates):
            y_s = d_s[:4]
            by_yr_idx.setdefault(y_s, []).append(idx_d)
        cur_yr_str = ser_dates[-1][:4]
        hist_yr_keys = sorted([y for y in by_yr_idx.keys() if y < cur_yr_str])[-10:]
        for y_k in hist_yr_keys:
            idxs = by_yr_idx[y_k]
            def _yr_med(s_arr):
                vs = [s_arr[j] for j in idxs if j < len(s_arr) and s_arr[j] is not None and np.isfinite(s_arr[j]) and s_arr[j] > 0]
                return round(float(np.median(vs)), 1) if vs else None
            r_pe = _yr_med(ser_pe)
            r_pfcf = _yr_med(ser_pfcf)
            r_pocf = _yr_med(ser_pocf)
            r_ps = _yr_med(ser_ps)
            r_pb = _yr_med(ser_pb)
            if any(x is not None for x in (r_pe, r_pfcf, r_pocf, r_ps, r_pb)):
                ann_years.append(y_k)
                ann_pe.append(r_pe)
                ann_pfcf.append(r_pfcf)
                ann_pocf.append(r_pocf)
                ann_ps.append(r_ps)
                ann_pb.append(r_pb)
        if any(x is not None for x in (pe_cur, pfcf_cur, pocf_cur, ps_cur, pb_cur)):
            ann_years.append("Actuel")
            ann_pe.append(round(pe_cur, 1) if pe_cur is not None else None)
            ann_pfcf.append(round(pfcf_cur, 1) if pfcf_cur is not None else None)
            ann_pocf.append(round(pocf_cur, 1) if pocf_cur is not None else None)
            ann_ps.append(round(ps_cur, 1) if ps_cur is not None else None)
            ann_pb.append(round(pb_cur, 1) if pb_cur is not None else None)

    if len(ann_years) >= 2:
        val["years"] = ann_years
        val["pe"] = ann_pe
        val["pfcf"] = ann_pfcf

    if isinstance(fair_value_data, dict) and fcf_ps_ttm is not None and np.isfinite(fcf_ps_ttm) and fcf_ps_ttm > 0:
        fair_value_data["fcf_ps_ttm"] = round(float(fcf_ps_ttm), 2)
        fair_value_data["fcf_method"] = fcf_ttm_method or "Standard FCF (OCF−CapEx)"
    val.update({
        "annual": {
            "years": ann_years,
            "pe": ann_pe,
            "pfcf": ann_pfcf,
            "pocf": ann_pocf,
            "ps": ann_ps,
            "pb": ann_pb,
        },
        "real_statement_years": sum(1 for y_s in sorted_yrs if (merged.get(y_s, {}).get("rev") is not None or merged.get(y_s, {}).get("ni") is not None or merged.get(y_s, {}).get("eps") is not None)),
        "pe_current": round(pe_cur, 2) if pe_cur is not None else val.get("pe_current"),
        "pe_median": round(pe_med10, 1) if pe_med10 is not None else val.get("pe_median"),
        "pe_median_10y": pe_med10,
        "pe_high": pe_hi,
        "pe_low": pe_lo,
        "forward_pe": round(fwd_pe_cur, 2) if fwd_pe_cur is not None else val.get("forward_pe"),
        "forward_pe_median_10y": fwd_pe_med10,
        "peg_ratio": round(peg_ratio, 2) if peg_ratio is not None else None,
        "pfcf_current": round(pfcf_cur, 2) if pfcf_cur is not None else val.get("pfcf_current"),
        "pfcf_method": fcf_ttm_method or "Standard FCF (OCF−CapEx)",
        "pfcf_median": round(pfcf_med10, 1) if pfcf_med10 is not None else val.get("pfcf_median"),
        "pfcf_median_10y": pfcf_med10,
        "pfcf_high": pfcf_hi,
        "pfcf_low": pfcf_lo,
        "pfg_ratio": round(pfg_ratio, 2) if pfg_ratio is not None else None,
        "pocf_current": round(pocf_cur, 2) if pocf_cur is not None else None,
        "pocf_median_10y": pocf_med10,
        "pocf_high": pocf_hi,
        "pocf_low": pocf_lo,
        "ps_current": round(ps_cur, 2) if ps_cur is not None else None,
        "ps_median_10y": ps_med10,
        "ps_high": ps_hi,
        "ps_low": ps_lo,
        "pb_current": round(pb_cur, 2) if pb_cur is not None else None,
        "pb_median_10y": pb_med10,
        "pb_high": pb_hi,
        "pb_low": pb_lo,
        "ev_ebitda": round(ev_eb_cur, 2) if ev_eb_cur is not None else val.get("ev_ebitda"),
        "div_yield_current": div_yield_cur,
        "div_yield_median_10y": div_yield_med10,
        "day_change_pct": day_chg_pct,
        "sources": sources,
        "series": {
            "dates": ser_dates,
            "pe": ser_pe,
            "pfcf": ser_pfcf,
            "pocf": ser_pocf,
            "ps": ser_ps,
            "pb": ser_pb,
        },
        "eps_history": {
            "years": eps_h_years,
            "eps": eps_h_vals,
            "perf": eps_perf,
            "cagr": eps_cagr_all,
        },
        "benchmarks": benchmarks,
    })
    return val


# ============================================================================
# CENTRE DE GESTION DES NEWS v4.12
# - Recommandations analystes multi-sources (fenêtre stricte 90 jours / 3 mois : Yahoo + Finnhub + FMP + RSS FR/EN structuré)
# - Résultats / Earnings & Transcripts récents uniquement (trimestriels année en cours + annuel N-1/N, zéro 2020/2021)
# - Nouvel onglet Communication (Conférences, Investor Days, Capital Markets Days, Keynotes, SEC 8-K 7.01)
# - Résumé structuré Points Positifs (pros) / Points Négatifs (cons) + Note d'impact moyenne (-10,00 à +10,00)
# ============================================================================
NEWS_CAT_WEIGHTS = {
    "Résultats & Guidance": 1.5,
    "Contrats & Carnet": 1.5,
    "FDA / Réglem.": 1.5,
    "M&A & Stratégie": 1.4,
    "Macro & Géopol.": 1.25,
    "Communication": 1.2,
    "Gouvernance": 1.1,
    "Recommandations": 1.0,
    "Analystes": 1.0,
    "Marché & Secteur": 0.45,
}

TIER1_ANALYST_FIRMS = {
    "goldman sachs", "morgan stanley", "jpmorgan", "jp morgan", "j.p. morgan",
    "bank of america", "bofa", "citigroup", "citi", "ubs", "barclays", "jefferies",
    "bernstein", "evercore", "bnp paribas", "exane", "oddo", "oddo bhf",
    "kepler cheuvreux", "kepler", "deutsche bank", "hsbc", "morningstar",
    "wells fargo", "rbc", "rbc capital", "stifel", "needham", "raymond james",
    "piper sandler", "wolfe", "td cowen", "cowen", "berenberg", "societe generale",
    "société générale", "credit agricole", "cic", "bryan garnier", "redburn",
    "cantor", "wedbush", "mizuho", "macquarie", "nomura", "bmo", "truist",
    "keybanc", "oppenheimer", "rosenblatt", "guggenheim", "baird", "william blair",
    "argus", "portzamparc", "gilbert dupont", "midcap partners", "tp icap",
    "invest securities", "alpha value", "alphavalue", "allinvest", "euroland"
}

KNOWN_ANALYST_FIRMS_DISPLAY = [
    ("Goldman Sachs", ["goldman sachs", "goldman"]),
    ("Morgan Stanley", ["morgan stanley"]),
    ("JPMorgan", ["jpmorgan", "jp morgan", "j.p. morgan"]),
    ("Bank of America", ["bank of america", "bofa", "bofa securities"]),
    ("Citigroup", ["citigroup", "citi "]),
    ("UBS", ["ubs"]),
    ("Barclays", ["barclays"]),
    ("Jefferies", ["jefferies"]),
    ("Bernstein", ["bernstein"]),
    ("Evercore ISI", ["evercore"]),
    ("BNP Paribas Exane", ["bnp paribas", "exane"]),
    ("Oddo BHF", ["oddo bhf", "oddo"]),
    ("Kepler Cheuvreux", ["kepler cheuvreux", "kepler"]),
    ("Deutsche Bank", ["deutsche bank"]),
    ("HSBC", ["hsbc"]),
    ("Morningstar", ["morningstar"]),
    ("Wells Fargo", ["wells fargo"]),
    ("RBC Capital", ["rbc capital", "rbc "]),
    ("Stifel", ["stifel"]),
    ("Berenberg", ["berenberg"]),
    ("Société Générale", ["société générale", "societe generale"]),
    ("CIC Market Solutions", ["cic market", "cic "]),
    ("Bryan Garnier", ["bryan garnier"]),
    ("Portzamparc", ["portzamparc"]),
    ("Gilbert Dupont", ["gilbert dupont"]),
    ("TP ICAP Midcap", ["tp icap", "midcap partners"]),
    ("Invest Securities", ["invest securities"]),
    ("AlphaValue", ["alphavalue", "alpha value"]),
    ("Wedbush", ["wedbush"]),
    ("Needham", ["needham"]),
    ("Piper Sandler", ["piper sandler"]),
    ("Raymond James", ["raymond james"]),
    ("TD Cowen", ["td cowen", "cowen"]),
    ("Cantor Fitzgerald", ["cantor fitzgerald", "cantor"]),
    ("Mizuho", ["mizuho"]),
    ("Baird", ["baird"]),
    ("KeyBanc", ["keybanc"]),
    ("Oppenheimer", ["oppenheimer"]),
    ("Truist", ["truist"]),
    ("Wolfe Research", ["wolfe research", "wolfe "]),
    ("Redburn Atlantic", ["redburn"]),
    ("Rosenblatt", ["rosenblatt"]),
    ("Guggenheim", ["guggenheim"]),
    ("BMO Capital", ["bmo capital", "bmo "]),
    ("Argus", ["argus"]),
    ("Zacks", ["zacks"]),
]

NEWS_CAT_RULES = [
    ("Recommandations", [
        "upgrade", "downgrade", "price target", "objectif de cours", "recommandation",
        "cuts rating", "cut rating", "cuts stock rating", "lowers rating", "slashes rating",
        "raises rating", "boosts rating", "hikes rating", "persiste à l'achat", "reste à l'achat",
        "maintient à l'achat", "confirme à l'achat", "overweight", "underweight", "outperform",
        "underperform", "buy rating", "sell rating", "surpondérer", "sous-pondérer",
        "relevé à achat", "dégradé à vendre", "relève son objectif", "abaisse son objectif",
        "maintient son opinion", "réitère", "initie le suivi", "initiates coverage",
        "raises target", "cuts target", "lowers target", "trims target", "maintains buy", "reiterates buy",
        "goldman sachs", "morgan stanley", "jpmorgan", "jp morgan", "ubs ", "jefferies", "bernstein",
        "oddo", "kepler", "exane", "morningstar", "barclays", "citigroup", "bank of america",
        "portzamparc", "gilbert dupont", "tp icap", "stifel", "berenberg", "wedbush", "bmo "
    ]),
    ("FDA / Réglem.", [
        "fda", "ema ", "phase 3", "phase iii", "phase 2", "clinical trial", "essai clinique",
        "approval", "approved", "homologation", "brevet", "patent", "antitrust", "regulator",
        "régulateur", "amende", "fine ", "lawsuit", "procès", "litige", "investigation",
        "enquête", "sanction", "tariff", "tarif douanier", "export ban", "embargo", "recall", "rappel"
    ]),
    ("Contrats & Carnet", [
        "contract", "contrat", "order", "commande", "backlog", "carnet", "deal", "partenariat",
        "partnership", "wins ", "remporte", "signe ", "signed ", "agreement", "accord",
        "awarded", "selected by", "lost customer", "perte client", "client clé", "walmart",
        "pentagon", "nato", "otan", "hyperscaler", "supply agreement", "multi-year", "pluriannuel"
    ]),
    ("Macro & Géopol.", [
        "geopolitic", "géopolitique", "tariff", "tarifs douaniers", "droits de douane",
        "trade war", "guerre commerciale", "sanction", "export control", "export ban", "embargo",
        "chips act", "ai act", "dma ", "dsa ", "defense budget", "budget défense", "réarmement",
        "nato spending", "dépenses militaires", "sovereign", "souveraineté", "supply chain",
        "chaîne d'approvisionnement", "interest rate", "taux d'intérêt", "rate cut", "rate hike",
        "baisse des taux", "hausse des taux", "federal reserve", "fed ", "ecb ", "bce ",
        "central bank", "banque centrale", "inflation", "recession", "récession", "macro",
        "surtaxe", "tax hike", "subsidy", "subvention", "energy transition", "transition énergétique",
        "grid modernization", "réseau électrique", "china tension", "us-china", "chine-états-unis",
        "taiwan", "taïwan", "middle east", "moyen-orient", "red sea", "mer rouge"
    ]),
    ("Communication", [
        "investor day", "capital markets day", "journée investisseurs", "fireside chat",
        "keynote", "conference transcript", "investor presentation", "présentation stratégique",
        "plan stratégique", "strategic plan", "annual meeting", "assemblée générale",
        "webcast", "gtc ", "ces ", "summit", "symposium", "presentation at", "presents at",
        "conférence investisseurs", "communication investisseurs", "reg fd"
    ]),
    ("Résultats & Guidance", [
        "earnings", "résultats", "chiffre d'affaires", "revenue", "guidance", "outlook",
        "prévisions", "objectifs", "profit warning", "avertissement", "q1 ", "q2 ", "q3 ", "q4 ",
        "s1 ", "s2 ", "fy2", "eps", "bnpa", "margin", "marge", "ebitda", "beats ", "misses ",
        "dépasse", "déçoit", "quarterly", "trimestriel", "annual results", "comptes annuels", "update"
    ]),
    ("M&A & Stratégie", [
        "acquisition", "acquire", "rachat de", "rachete", "rachète", "merger", "fusion",
        "takeover", "opa ", "buyout", "spinoff", "spin-off", "scission", "cession", "divest",
        "joint venture", "restructuring", "restructuration", "layoff", "licenciement",
        "buyback", "rachat d'actions", "share repurchase", "dividend", "dividende", "capital raise",
        "augmentation de capital", "offering", "dilution"
    ]),
    ("Gouvernance", [
        "ceo", "cfo", "pdg", "directeur général", "board", "conseil d'administration",
        "resigns", "démission", "steps down", "depart", "départ", "appoints", "nomme",
        "insider", "activist", "activiste", "scandal", "fraud", "fraude", "accounting"
    ]),
]

NEWS_POS_PATTERNS = [
    (6.5, [
        "fda approval", "fda approves", "approved by fda", "approbation fda", "mega contract",
        "contrat majeur", "contrat record", "raises guidance", "raises outlook", "relève ses objectifs",
        "relève sa guidance", "record backlog", "carnet record", "breakthrough", "transformative",
        "transformatrice", "game-changer", "blockbuster"
    ]),
    (4.5, [
        "beats estimates", "beats expectations", "tops estimates", "dépasse les attentes",
        "meilleur qu'attendu", "strong growth", "forte croissance", "surge in orders", "wins contract",
        "wins major", "remporte un contrat", "remporte le contrat", "major contract", "major partnership",
        "partenariat stratégique", "strategic partnership", "multi-year deal", "contrat pluriannuel",
        "share buyback", "rachat d'actions", "dividend hike", "hausse du dividende",
        "upgraded to buy", "recommandation à l'achat", "relevé à achat", "hyperscaler"
    ]),
    (2.8, [
        "upgrade", "raises target", "target raised", "objectif relevé", "relève son objectif",
        "raises rating", "boosts target", "hikes target", "outperform", "overweight", "surperformance",
        "expands", "expansion", "record revenue", "chiffre d'affaires record", "accelerates", "accélère",
        "profit jumps", "bénéfice en hausse", "new deal", "nouvel accord", "launch", "lancement",
        "unveils", "dévoile", "positive trial", "résultats positifs", "new product", "nouveau produit",
        "roadmap", "feuille de route", "long-term target", "objectifs moyen terme", "plan stratégique",
        "strategic plan", "ai platform", "new platform", "acquires", "acquisition stratégique",
        "defense budget", "budget défense", "nato spending", "dépenses militaires", "réarmement",
        "chips act", "subsidy", "subvention", "tariff exemption", "exempté de tarifs", "rate cut",
        "baisse des taux", "tailwind", "vent porteur", "strategic expansion", "déploiement stratégique"
    ]),
    (1.4, [
        "persiste à l'achat", "reste à l'achat", "maintient à l'achat", "confirme à l'achat",
        "rises", "rise", "gains", "gain", "jumps", "jump", "surges", "surge", "soars", "soar",
        "rallies", "rally", "rebounds", "rebound", "climbs", "progresse", "grimpe", "rebondit",
        "solide", "solid", "resilient", "résilient", "bullish", "optimiste", "momentum",
        "strong demand", "forte demande", "innovation", "ai demand", "demande ia", "margin expansion",
        "growth", "croissance", "investment", "investissements", "prioritises investment", "prioritizes investment"
    ]),
]

NEWS_NEG_PATTERNS = [
    (-7.5, [
        "profit warning", "avertissement sur résultats", "cuts guidance", "slashes guidance",
        "abaisse ses objectifs", "abaisse sa guidance", "fda rejects", "complete response letter",
        "clinical failure", "échec clinique", "fraud", "fraude", "sec probe", "enquête sec",
        "lost major customer", "perte d'un client clé", "bankruptcy", "faillite", "halted trial", "essai suspendu"
    ]),
    (-5.0, [
        "misses estimates", "misses expectations", "déçoit", "inférieur aux attentes",
        "downgraded to sell", "dégradé à vendre", "antitrust lawsuit", "poursuite antitrust",
        "export ban", "interdiction d'export", "major fine", "lourde amende", "ceo resigns",
        "démission du pdg", "dilutive offering", "augmentation de capital", "pricing pressure",
        "guerre des prix", "margin squeeze", "chute en bourse", "plonge en bourse", "dévisse"
    ]),
    (-3.0, [
        "downgrade", "cuts rating", "cut rating", "cuts stock rating", "lowers rating", "slashes rating",
        "cuts target", "lowers target", "trims target", "target cut", "objectif abaissé", "abaisse son objectif",
        "underperform", "underweight", "sous-performance", "investigation", "enquête", "lawsuit",
        "procès", "litige", "recall", "rappel", "slowdown", "ralentissement", "layoffs", "licenciements",
        "tariff", "tarifs douaniers", "weak demand", "demande faible", "disappoints", "disappointing",
        "margin pressure", "margin uncertainty", "incertitude sur les marges", "capex surge", "hausse des coûts",
        "selloff", "sell-off", "shortfall", "trade war", "guerre commerciale", "export control",
        "contrôle des exportations", "sanctions", "droits de douane", "surtaxe", "tax hike",
        "geopolitical risk", "risque géopolitique", "geopolitical tension", "tensions géopolitiques",
        "supply chain disruption", "rupture d'approvisionnement", "regulatory crackdown", "amende record"
    ]),
    (-1.4, [
        "shares fall", "stock falls", "falls", "drops", "shares drop", "stock drops", "slides",
        "shares slide", "plunges", "tumbles", "slumps", "recule", "chute", "baisse", "plonge",
        "repli", "risk", "risque", "concern", "inquiétude", "headwind", "vents contraires",
        "bearish", "warning", "alerte", "volatile", "delay", "retard", "cautious", "prudent",
        "uncertainty", "incertitude", "under pressure", "sous pression", "weakness", "faiblesse",
        "miss", "missed", "competition", "concurrence", "cost pressure"
    ]),
]

CATALYST_PATTERNS = (
    "fda approval", "fda approves", "approbation fda", "phase 3", "phase iii", "breakthrough",
    "mega contract", "contrat majeur", "contrat record", "major contract", "wins contract", "wins major",
    "remporte un contrat", "remporte le contrat", "record backlog", "carnet record", "multi-year", "pluriannuel",
    "hyperscaler", "strategic partnership", "partenariat stratégique", "major partnership", "supply agreement",
    "raises guidance", "raises outlook", "relève ses objectifs", "relève sa guidance",
    "investor day", "capital markets day", "plan stratégique", "strategic plan", "long-term target",
    "objectifs moyen terme", "roadmap", "feuille de route", "transformative", "transformatrice",
    "unveils", "dévoile", "next-gen", "nouvelle génération", "new platform", "ai platform",
    "acquisition", "acquire", "rachat de", "rachète", "merger", "fusion", "spinoff", "spin-off",
    "share buyback", "rachat d'actions", "launch", "lancement"
)

JUNK_SEO_PATTERNS = (
    "objectif de cours et consensus", "consensus des analystes", "cours de l'action", "cotation en direct",
    "fiche valeur", "stock price today", "live stock price", "quote and news", "market cap history",
    "toutes les recommandations des analystes", "les recommandations des analystes du",
    "les avis des analystes du", "recommandations des analystes :", "analyst ratings roundup",
    "stocks to watch", "top stocks to buy", "best stocks to buy", "why investors should",
    "motley fool", "3 stocks", "5 stocks", "7 stocks", "10 stocks"
)

SEC_8K_ITEM_META = {
    "1.01": ("Accord matériel important (8-K)", "Contrats & Carnet", 3.5),
    "1.02": ("Résiliation d'un accord matériel (8-K)", "Contrats & Carnet", -5.0),
    "2.01": ("Acquisition ou cession d'actifs majeure (8-K)", "M&A & Stratégie", 2.0),
    "2.02": ("Publication de résultats financiers (8-K)", "Résultats & Guidance", 0.5),
    "2.05": ("Plan de restructuration / coûts (8-K)", "M&A & Stratégie", -3.0),
    "2.06": ("Dépréciation d'actifs matérielle (8-K)", "Résultats & Guidance", -4.5),
    "4.02": ("Retraitement comptable — alerte (8-K)", "Gouvernance", -8.0),
    "5.02": ("Changement de dirigeant / administrateur (8-K)", "Gouvernance", -1.5),
    "7.01": ("Présentation & Communication investisseurs (SEC 8-K Reg FD)", "Communication", 0.8),
    "8.01": ("Événement corporatif significatif (8-K)", "M&A & Stratégie", 1.0),
}


def _is_relevant_to_stock(title, summary, name, ysym=""):
    """Vérifie strictement que l'article porte bien sur la valeur (élimine les hors-sujets Google News RSS)."""
    txt = f"{title or ''} {summary or ''}".lower()
    if not txt.strip():
        return False
    clean_n = re.sub(r"\s*\([^)]*\)", "", str(name or "")).strip().lower()
    # Retirer les suffixes juridiques génériques
    generic = {"corp", "corporation", "inc", "ltd", "limited", "plc", "sa", "s.a.", "se", "nv", "n.v.", "ag", "group", "holdings", "holding", "company", "co", "technologies", "technology", "international", "therapeutics", "financial", "energy", "materials", "properties", "brands", "outdoor", "systems", "environnement", "cement", "foods", "mines", "mining", "gold", "metals", "medicines", "biologics", "biotech", "pharma", "pharmaceuticals", "semiconductor", "semiconductors", "aerospace", "defense", "royalties", "shipbuilding", "sistemas", "gourmet", "retailing", "superconductor", "resources", "internet", "platforms", "networks", "software", "solutions", "industries"}
    tokens = [w for w in re.split(r"[^a-z0-9àâäéèêëïîôöùûüç]+", clean_n) if len(w) >= 3 and w not in generic]
    if clean_n and len(clean_n) >= 3 and clean_n in txt:
        return True
    if tokens:
        # Le mot-clé principal de la marque (ex: "adyen", "nvidia", "wolters", "essilorluxottica") doit être présent
        primary = tokens[0]
        if len(primary) >= 4 and primary in txt:
            return True
        if len(tokens) >= 2 and all(t in txt for t in tokens[:2]):
            return True
        if len(primary) == 3 and re.search(rf"\b{re.escape(primary)}\b", txt):
            return True
    base_sym = (ysym or "").split(".")[0].strip().lower()
    if base_sym and len(base_sym) >= 2 and not base_sym.isdigit():
        if re.search(rf"\b{re.escape(base_sym)}\b", txt):
            return True
    return False


def _is_junk_or_roundup(title, summary=""):
    """Élimine les pages SEO statiques (consensus/cotation) et les revues multi-valeurs sans avis propre."""
    t_low = str(title or "").strip().lower()
    full = f"{t_low} {str(summary or '').lower()}"
    if any(k in full for k in JUNK_SEO_PATTERNS):
        return True
    # Titre SEO du type "Adyen N.V.: Objectif de Cours ... | NL0012969182 | Zonebourse"
    if re.search(r"\b[a-z]{2}[0-9a-z]{9}[0-9]\b", t_low) and "|" in t_low:
        return True
    # Revue multi-valeurs énumérant >= 4 sociétés séparées par des virgules dans le titre
    if t_low.count(",") >= 4 and any(k in t_low for k in ("recommandation", "analyste", "actions", "valeurs", "stocks", "movers", "picks")):
        return True
    return False


MACRO_GEOPOL_PATTERNS = (
    "geopolitic", "géopolitique", "tariff", "tarifs douaniers", "droits de douane", "trade war",
    "guerre commerciale", "sanction", "export ban", "export control", "contrôle des exportations",
    "embargo", "china", "chine", "taiwan", "taïwan", "russia", "ukraine", "middle east", "moyen-orient",
    "red sea", "mer rouge", "nato", "otan", "defense budget", "budget défense", "réarmement",
    "dépenses militaires", "sovereign", "souveraineté", "chips act", "ai act", "dma ", "dsa ",
    "subsidy", "subvention", "interest rate", "taux d'intérêt", "rate cut", "rate hike",
    "baisse des taux", "hausse des taux", "federal reserve", "fed ", "ecb ", "bce ", "central bank",
    "banque centrale", "inflation", "recession", "récession", "macro", "gdp", "pib", "surtaxe",
    "fiscal", "tax hike", "antitrust", "regulator", "régulateur", "réglementation", "regulation",
    "supply chain", "chaîne d'approvisionnement", "bottleneck", "goulot d'étranglement",
    "energy transition", "transition énergétique", "grid", "réseau électrique", "oil price",
    "cours du pétrole", "gold price", "uranium", "copper", "cuivre", "matières premières",
    "strategic shift", "virage stratégique", "strategic", "stratégique", "policy", "politique publique",
    "market share", "part de marché", "disruption", "ai infrastructure", "datacenter", "data center"
)

SCHEDULED_EARNINGS_PATTERNS = (
    "résultats t1", "résultats t2", "résultats t3", "résultats t4",
    "résultats s1", "résultats s2", "résultats h1", "résultats h2",
    "résultats trimestriels", "résultats semestriels", "résultats annuels",
    "rapport annuel", "comptes annuels", "comptes semestriels",
    "quarterly results", "half-year results", "full-year results", "annual results",
    "earnings call", "earnings release", "q1 202", "q2 202", "q3 202", "q4 202",
    "s1 202", "s2 202", "h1 202", "h2 202", "fy202", "q1 update", "q2 update", "q3 update", "q4 update",
    "q1 results", "q2 results", "q3 results", "q4 results", "chiffre d'affaires t", "chiffre d'affaires s"
)

UNSCHEDULED_SHOCK_PATTERNS = (
    "profit warning", "avertissement sur résultats", "cuts guidance", "slashes guidance",
    "abaisse ses objectifs", "abaisse sa guidance", "cuts rating", "downgrade", "dégrade"
)


def _is_scheduled_earnings(title="", summary="", category="", item_type=""):
    """Identifie les publications programmées (trimestrielles, semestrielles, annuelles)."""
    if item_type in ("earnings", "earnings_transcript"):
        return True
    txt = f"{title or ''} {summary or ''}".lower()
    if any(k in txt for k in UNSCHEDULED_SHOCK_PATTERNS):
        return False
    if category == "Résultats & Guidance" and any(k in txt for k in SCHEDULED_EARNINGS_PATTERNS):
        return True
    return False


def _is_bad_news(title="", summary="", category="", score=0.0, item_type=""):
    """Toute news négative qui n'est PAS une publication programmée (trimestrielle, semestrielle ou annuelle)."""
    if float(score or 0.0) >= 0:
        return False
    if _is_scheduled_earnings(title, summary, category, item_type):
        return False
    return True


def _is_macro_news(title="", summary="", category="", item_type=""):
    """Identifie les news géopolitiques, macroéconomiques ou stratégiques pouvant affecter la société."""
    if item_type == "macro" or category == "Macro & Géopol.":
        return True
    txt = f"{title or ''} {summary or ''}".lower()
    return any(k in txt for k in MACRO_GEOPOL_PATTERNS)


def _is_catalyst_news(title, summary="", category="", score=0.0, item_type=""):
    """Détermine si la news est un catalyseur stratégique & transformateur portant une attente élevée."""
    sc = float(score or 0.0)
    if sc < 2.0:
        return False
    if category in ("Contrats & Carnet", "FDA / Réglem.", "M&A & Stratégie"):
        return True
    txt = f"{title or ''} {summary or ''}".lower()
    if any(k in txt for k in CATALYST_PATTERNS):
        return True
    if category in ("Communication", "Macro & Géopol.") and sc >= 2.2:
        return True
    if item_type in ("earnings", "earnings_transcript") and sc >= 3.5:
        return True
    return False


def _stmt_val(df, col, candidates):
    """Extrait proprement une valeur numérique depuis un DataFrame yfinance (quarterly_income_stmt / financials)."""
    row = find_row(df, candidates)
    if row is None:
        return None
    if col in row.index:
        return safe_float(row.get(col))
    return None


def _is_tier1_firm(firm_name):
    fl = str(firm_name or "").lower()
    return any(t in fl for t in TIER1_ANALYST_FIRMS)


def _grade_polarity(grade_str):
    g = str(grade_str or "").strip().lower()
    if not g:
        return 0
    if any(k in g for k in ("strong buy", "top pick", "conviction", "buy", "outperform", "overweight", "accumulate", "add", "achat", "surperform", "surpondér", "positive", "renforcer")):
        return 1
    if any(k in g for k in ("strong sell", "sell", "underperform", "underweight", "reduce", "vendre", "alléger", "sous-perform", "sous-pondér", "negative")):
        return -1
    return 0


def _translate_grade_fr(grade_str):
    g = str(grade_str or "").strip()
    if not g:
        return ""
    gl = g.lower()
    mapping = {
        "strong buy": "Achat Fort", "buy": "Achat", "outperform": "Surperformance",
        "overweight": "Surpondérer", "sector outperform": "Surperformance sect.",
        "market outperform": "Surperformance", "accumulate": "Accumuler", "add": "Renforcer",
        "hold": "Conserver", "neutral": "Neutre", "equal-weight": "Pondération neutre",
        "equal weight": "Pondération neutre", "market perform": "Perf. en ligne",
        "sector perform": "Perf. en ligne", "in-line": "En ligne", "peer perform": "Perf. en ligne",
        "underperform": "Sous-performance", "underweight": "Sous-pondérer",
        "sell": "Vendre", "reduce": "Alléger", "strong sell": "Vente Forte",
        "achat fort": "Achat Fort", "achat": "Achat", "surperformance": "Surperformance",
        "surpondérer": "Surpondérer", "renforcer": "Renforcer", "accumuler": "Accumuler",
        "conserver": "Conserver", "neutre": "Neutre", "alléger": "Alléger",
        "sous-pondérer": "Sous-pondérer", "sous-performance": "Sous-performance", "vendre": "Vendre",
    }
    return mapping.get(gl, g)


def _snap_01(val, lo=-10.0, hi=10.0):
    """Arrondit strictement au pas de 0,10 point dans l'intervalle [lo, hi]."""
    clamped = max(lo, min(hi, float(val)))
    return round(round(clamped * 10.0) / 10.0, 2)


def _score_analyst_recommendation(firm, action_raw, from_grade, to_grade, from_target, to_target, price_now=None):
    """Barème strict au pas de 0,10 point pour chaque recommandation analyste (plafonné ±4,50)."""
    act = str(action_raw or "").strip().lower()
    to_pol = _grade_polarity(to_grade)
    from_pol = _grade_polarity(from_grade)
    parts = []
    score = 0.0

    # 1. Base selon nature de l'action & opinion (paliers stricts 0,10)
    if act in ("up", "upgrade", "upgraded", "relèvement"):
        action_label = "Relèvement"
        base = 1.50 if to_pol > 0 else 0.80
        parts.append(f"Relèvement vers {_translate_grade_fr(to_grade) or 'positif'} (+{base:.2f})")
        score += base
    elif act in ("down", "downgrade", "downgraded", "dégradation"):
        action_label = "Dégradation"
        base = -2.00 if to_pol < 0 else -1.30
        parts.append(f"Dégradation vers {_translate_grade_fr(to_grade) or 'prudent'} ({base:.2f})")
        score += base
    elif act in ("init", "initiated", "initiate", "initiation"):
        action_label = "Initiation"
        base = 0.80 if to_pol > 0 else (-0.80 if to_pol < 0 else 0.10)
        parts.append(f"Initiation à {_translate_grade_fr(to_grade) or 'Neutre'} ({'+' if base >= 0 else ''}{base:.2f})")
        score += base
    elif act in ("reit", "reiterate", "reiterated", "main", "maintain", "maintained", "maintien", "réitéré"):
        action_label = "Réitéré" if act.startswith("reit") or act.startswith("réit") else "Maintenu"
        if to_pol > 0:
            base = 0.30
            parts.append("Opinion positive maintenue (+0.30)")
        elif to_pol < 0:
            base = -0.30
            parts.append("Opinion prudente/négative maintenue (-0.30)")
        else:
            base = 0.0
            parts.append("Opinion neutre maintenue (0.00)")
        score += base
    else:
        action_label = "Révision"
        if to_pol > from_pol:
            base = 0.80
            parts.append("Inflexion positive de l'opinion (+0.80)")
        elif to_pol < from_pol:
            base = -0.80
            parts.append("Inflexion négative de l'opinion (-0.80)")
        elif to_pol > 0:
            base = 0.30
            parts.append("Suivi positif (+0.30)")
        elif to_pol < 0:
            base = -0.30
            parts.append("Suivi négatif (-0.30)")
        else:
            base = 0.0
        score += base

    # 2. Révision de l'objectif de cours (from_target -> to_target ou potentiel vs cours)
    target_chg_pct = None
    upside_pct = None
    if to_target and to_target > 0 and price_now and price_now > 0:
        upside_pct = round(((to_target - price_now) / price_now) * 100.0, 1)
    if from_target and from_target > 0 and to_target and to_target > 0:
        target_chg_pct = round(((to_target - from_target) / from_target) * 100.0, 1)
        if target_chg_pct > 0.5:
            tp_pts = 1.50 if target_chg_pct >= 25 else 1.00 if target_chg_pct >= 12 else 0.50 if target_chg_pct >= 5 else 0.20
            score += tp_pts
            parts.append(f"Objectif relevé de +{target_chg_pct:.1f}% (+{tp_pts:.2f})")
        elif target_chg_pct < -0.5:
            tp_pts = -1.50 if target_chg_pct <= -25 else -1.00 if target_chg_pct <= -12 else -0.50 if target_chg_pct <= -5 else -0.20
            score += tp_pts
            parts.append(f"Objectif abaissé de {target_chg_pct:.1f}% ({tp_pts:.2f})")
        else:
            parts.append("Objectif inchangé (0.00)")
    elif upside_pct is not None:
        if upside_pct >= 25:
            score += 0.50
            parts.append(f"Potentiel cible +{upside_pct:.1f}% (+0.50)")
        elif upside_pct >= 10:
            score += 0.30
            parts.append(f"Potentiel cible +{upside_pct:.1f}% (+0.30)")
        elif upside_pct <= -10:
            score -= 0.50
            parts.append(f"Cible sous le cours {upside_pct:.1f}% (-0.50)")

    # 3. Bonus maison de référence (Tier-1) ±0.30 dans le sens du signal
    tier1 = _is_tier1_firm(firm)
    if tier1 and abs(score) >= 0.20:
        t_pts = 0.30 if score > 0 else -0.30
        score += t_pts
        parts.append(f"Maison Tier-1 ({'+' if t_pts > 0 else ''}{t_pts:.2f})")

    score = _snap_01(score, -4.50, 4.50)
    rationale = " • ".join(parts) if parts else "Révision analyste sans variation chiffrée."
    return action_label, score, rationale, target_chg_pct, upside_pct, tier1


def _parse_analyst_rec_from_article(title, summary, source, url, dt_iso, name, currency, price_now=None):
    """Transforme un article presse analyste (Zonebourse, Investing, MarketBeat, Benzinga, Boursier...) en recommandation structurée."""
    full_txt = f"{title or ''} {summary or ''}"
    low = full_txt.lower()

    if _is_junk_or_roundup(title, summary):
        return None

    # Vérifie que l'article concerne réellement une recommandation / un objectif de cours
    rec_triggers = (
        "price target", "objectif de cours", "objectif relevé", "objectif abaissé", "relève son objectif",
        "abaisse son objectif", "ajuste son objectif", "vise désormais", "recommandation", "upgrade", "downgrade",
        "cuts rating", "cut rating", "cuts stock rating", "lowers rating", "slashes rating", "raises rating",
        "initiates coverage", "initie le suivi", "maintains ", "reiterates ", "maintient ", "réitère ",
        "persiste à l'achat", "reste à l'achat", "relevé à ", "dégradé à ", "passe à l'achat", "à l'achat",
        "surperformance", "surpondérer", "outperform", "overweight", "underperform", "underweight",
        "buy rating", "sell rating", "pt raised", "pt lowered", "trims target", "cuts target", "raises target"
    )
    has_rating_regex = bool(re.search(r"(?:cuts?|lowers?|slashes?|raises?|hikes?|boosts?)\s+[a-z0-9&'.-]+(?:\s+stock)?\s+rating", low))
    if not has_rating_regex and not any(k in low for k in rec_triggers):
        return None

    # 1. Maison d'analyse
    firm = None
    for disp_name, pats in KNOWN_ANALYST_FIRMS_DISPLAY:
        if any(p in low for p in pats):
            firm = disp_name
            break
    if not firm:
        firm = source or "Analyste"

    # 2. Action
    act_raw = "rev"
    if any(k in low for k in ("upgrade", "raises rating", "boosts rating", "hikes rating", "relève sa recommandation", "relevé à ", "passe à l'achat", "passe à surperformance", "rehausse sa recommandation")):
        act_raw = "up"
    elif any(k in low for k in ("downgrade", "cuts rating", "cut rating", "cuts stock rating", "lowers rating", "slashes rating", "dégrade", "abaisse sa recommandation", "passe à vendre", "passe à neutre", "passe à conserver")) or re.search(r"cuts\s+\w+(?:\s+\w+)?\s+rating", low):
        act_raw = "down"
    elif any(k in low for k in ("initiates", "initiate coverage", "initie le suivi", "entame le suivi", "démarre le suivi")):
        act_raw = "init"
    elif any(k in low for k in ("maintains", "reiterates", "maintient", "réitère", "persiste à", "confirme son opinion", "confirme son conseil", "reste à ")):
        act_raw = "reit"

    # 3. Opinion (ToGrade)
    to_grade = ""
    grade_checks = [
        ("Achat Fort", ["strong buy", "achat fort", "conviction buy", "top pick"]),
        ("Achat", ["buy rating", "to buy", "at buy", "reiterates buy", "maintains buy", "buy,", "à l'achat", "à achat", "achat sur", "recommande l'achat", "conseil d'achat"]),
        ("Surperformance", ["outperform", "surperformance", "surperformer"]),
        ("Surpondérer", ["overweight", "surpondérer", "surpondération"]),
        ("Renforcer", ["accumulate", "renforcer", "accumuler"]),
        ("Sous-performance", ["underperform", "sous-performance"]),
        ("Sous-pondérer", ["underweight", "sous-pondérer"]),
        ("Vendre", ["sell rating", "to sell", "at sell", "reiterates sell", "maintains sell", "sell,", "à vendre", "alléger", "reduce"]),
        ("Conserver", ["hold rating", "to hold", "at hold", "reiterates hold", "maintains hold", "hold,", "conserver"]),
        ("Neutre", ["neutral", "equal-weight", "equal weight", "market perform", "sector perform", "neutre", "en ligne"]),
    ]
    for g_fr, kws in grade_checks:
        if any(k in low for k in kws):
            to_grade = g_fr
            break

    # 4. Objectif de cours (de X à Y, ou cible Y)
    from_tp, to_tp = None, None
    # Pattern "de 180 à 210" / "from $180 to $210"
    m_pair = re.search(
        r"(?:from|de)\s*[$€£]?\s*(\d{1,5}(?:[.,]\d{1,2})?)\s*(?:€|\$|£|eur|usd|gbp|cad|chf|dkk)?\s*(?:to|à|vers|->|→)\s*[$€£]?\s*(\d{1,5}(?:[.,]\d{1,2})?)",
        full_txt, re.I
    )
    if m_pair:
        v1 = safe_float(m_pair.group(1).replace(",", "."))
        v2 = safe_float(m_pair.group(2).replace(",", "."))
        if v1 and v2 and v1 > 0 and v2 > 0:
            # Filtre anti-année (ex: "de 2025 à 2026")
            if not (2018 <= v1 <= 2032 and 2018 <= v2 <= 2032 and abs(v2 - v1) <= 2):
                from_tp, to_tp = v1, v2

    if to_tp is None:
        m_single = re.search(
            r"(?:price target|pt|target|objectif(?:\s+de\s+cours)?|cible|vise)\s*(?:raised|cut|lowered|hiked|trimmed|set|maintained|relevé|abaissé|fixé|porté|maintenu|à|to|at|de)?\s*(?:to|at|à|de)?\s*[$€£]?\s*(\d{1,5}(?:[.,]\d{1,2})?)",
            full_txt, re.I
        )
        if m_single:
            v_s = safe_float(m_single.group(1).replace(",", "."))
            if v_s and v_s > 0 and not (2018 <= v_s <= 2032):
                # Garde-fou cohérence vs cours actuel (entre 0.25x et 4.5x du cours si connu)
                if not price_now or (0.25 * price_now <= v_s <= 4.5 * price_now):
                    to_tp = v_s

    # Bonus directionnel si "objectif relevé/abaissé" sans chiffres exacts
    act_lbl, sc, rationale, tp_chg, up_pct, tier1 = _score_analyst_recommendation(
        firm, act_raw, "", to_grade, from_tp, to_tp, price_now=price_now
    )
    if from_tp is None:
        if any(k in low for k in ("raises price target", "raises target", "target raised", "pt raised", "relève son objectif", "objectif relevé", "rehausse son objectif", "porte son objectif")):
            sc = _snap_01(sc + 0.50, -4.50, 4.50)
            rationale += " • Objectif relevé (+0.50)"
        elif any(k in low for k in ("lowers price target", "cuts target", "trims target", "target cut", "pt lowered", "abaisse son objectif", "objectif abaissé", "réduit son objectif")):
            sc = _snap_01(sc - 0.50, -4.50, 4.50)
            rationale += " • Objectif abaissé (-0.50)"
    if any(k in low for k in ("margin uncertainty", "margin pressure", "shares fall", "stock falls", "chute en bourse")):
        sc = _snap_01(sc - 0.80, -4.50, 4.50)
        rationale += " • Contexte marges/réaction marché négatif (-0.80)"
    elif any(k in low for k in ("shares jump", "shares surge", "strong growth", "raises guidance")):
        sc = _snap_01(sc + 0.60, -4.50, 4.50)
        rationale += " • Contexte opérationnel porteur (+0.60)"
    if abs(sc) < 0.25:
        return None

    curr = currency or "USD"
    bullets = [
        f"Maison / Source : {firm}{' (Tier-1)' if tier1 else ''} (via {source or 'Presse'})",
        f"Action / Opinion : {act_lbl}" + (f" — {to_grade}" if to_grade else ""),
    ]
    if from_tp and to_tp:
        chg_s = f" ({'+' if (tp_chg or 0) > 0 else ''}{tp_chg:.1f}%)" if tp_chg is not None else ""
        bullets.append(f"Objectif révisé : de {from_tp:.2f} à {to_tp:.2f} {curr}{chg_s}")
    elif to_tp:
        bullets.append(f"Objectif mentionné : {to_tp:.2f} {curr}")
    if up_pct is not None and price_now:
        bullets.append(f"Écart vs cours actuel ({price_now:.2f} {curr}) : {'+' if up_pct > 0 else ''}{up_pct:.1f}%")

    slug = re.sub(r"[^a-z0-9]", "", f"{firm}_{title}".lower())[:28]
    return {
        "id": f"recp_{dt_iso}_{slug}",
        "item_type": "recommendation",
        "title": title,
        "summary": summary or f"{firm} : {act_lbl}" + (f" ({to_grade})" if to_grade else "") + (f" • Cible {to_tp:.2f} {curr}" if to_tp else ""),
        "content": summary or f"Note analyste relayée par {source or 'la presse financière'} le {dt_iso} : « {title} ».",
        "highlights": bullets,
        "impact_rationale": rationale,
        "source": firm if firm != (source or "") else (source or firm),
        "url": url or "",
        "date": dt_iso,
        "category": "Recommandations",
        "score": sc,
        "sources_count": 1,
        "ai_scored": False,
        "rec_meta": {
            "firm": firm,
            "action": act_raw,
            "action_label": act_lbl,
            "from_grade": None,
            "to_grade": to_grade or None,
            "from_target": round(from_tp, 2) if from_tp else None,
            "to_target": round(to_tp, 2) if to_tp else None,
            "target_change_pct": tp_chg,
            "upside_pct": up_pct,
            "currency": curr,
            "tier1": tier1,
        },
    }


def _fetch_fmp_analyst_recommendations(ysym, name, currency, price_now=None, cutoff_iso="", max_items=10):
    """Optionnel (FMP_API_KEY) : recommandations & révisions d'objectifs (US + Europe) sur les 90 derniers jours."""
    api_key = os.environ.get("FMP_API_KEY", "").strip()
    if not api_key or not ysym or _API_QUOTA["fmp"] >= 195:
        return []
    items = []
    curr = currency or "USD"
    try:
        _API_QUOTA["fmp"] += 1
        url = f"https://financialmodelingprep.com/api/v4/upgrades-downgrades?symbol={urllib.parse.quote(ysym)}&apikey={urllib.parse.quote(api_key)}"
        rows = _http_get_json_custom(url, timeout=7)
        if isinstance(rows, list):
            for r in rows[:max_items * 2]:
                dt_iso = str(r.get("publishedDate") or "")[:10]
                if not dt_iso or (cutoff_iso and dt_iso < cutoff_iso):
                    continue
                firm = str(r.get("gradingCompany") or "").strip()
                if not firm:
                    continue
                act_raw = str(r.get("action") or "").strip()
                to_g = str(r.get("newGrade") or "").strip()
                from_g = str(r.get("previousGrade") or "").strip()
                act_lbl, sc, rationale, tp_chg, up_pct, tier1 = _score_analyst_recommendation(
                    firm, act_raw, from_g, to_g, None, None, price_now=price_now
                )
                to_fr = _translate_grade_fr(to_g)
                from_fr = _translate_grade_fr(from_g)
                grade_txt = f"{from_fr} → {to_fr}" if (from_fr and to_fr and from_fr != to_fr) else (to_fr or "Suivi")
                slug = re.sub(r"[^a-z0-9]", "", f"{firm}_{act_lbl}_{to_g}".lower())[:28]
                items.append({
                    "id": f"recfmp_{dt_iso}_{slug}",
                    "item_type": "recommendation",
                    "title": f"{firm} : {act_lbl} ({grade_txt})",
                    "summary": f"{act_lbl} sur {name} : {grade_txt}.",
                    "content": str(r.get("newsTitle") or f"Le {dt_iso}, {firm} a publié une note « {act_lbl} » sur {name} ({grade_txt})."),
                    "highlights": [f"Maison d'analyse : {firm}{' (Tier-1)' if tier1 else ''}", f"Action / Opinion : {act_lbl} — {grade_txt}"],
                    "impact_rationale": rationale,
                    "source": firm,
                    "url": str(r.get("newsURL") or f"https://finance.yahoo.com/quote/{urllib.parse.quote(ysym)}/analysis/"),
                    "date": dt_iso,
                    "category": "Recommandations",
                    "score": sc,
                    "sources_count": 1,
                    "ai_scored": False,
                    "rec_meta": {
                        "firm": firm, "action": act_raw, "action_label": act_lbl,
                        "from_grade": from_fr or None, "to_grade": to_fr or None,
                        "from_target": None, "to_target": None, "target_change_pct": None,
                        "upside_pct": None, "currency": curr, "tier1": tier1,
                    },
                })
                if len(items) >= max_items:
                    break
    except Exception:
        pass
    return items


def _fetch_analyst_recommendations(tk, ysym, name, currency, price_now=None, max_items=12, days_window=90):
    """Récupère les recommandations et objectifs révisés des 3 derniers mois (90 jours) : Yahoo + Finnhub + FMP + Google News RSS FR/EN."""
    items = []
    seen_keys = set()
    curr = currency or "USD"
    cutoff_iso = (datetime.now(timezone.utc) - pd.Timedelta(days=days_window)).strftime("%Y-%m-%d")

    # 1) yfinance upgrades_downgrades (filtré strictement sur les 90 derniers jours)
    if tk is not None:
        try:
            ud = tk.upgrades_downgrades
            if ud is not None and hasattr(ud, "empty") and not ud.empty:
                df = ud.copy().sort_index(ascending=False).head(35)
                for idx_dt, row in df.iterrows():
                    try:
                        dt_iso = pd.Timestamp(idx_dt).strftime("%Y-%m-%d")
                    except Exception:
                        dt_iso = str(idx_dt)[:10]
                    if len(dt_iso) < 10 or dt_iso < cutoff_iso:
                        continue
                    firm = str(row.get("Firm") or "").strip()
                    if not firm:
                        continue
                    act_raw = str(row.get("Action") or "").strip()
                    to_g = str(row.get("ToGrade") or "").strip()
                    from_g = str(row.get("FromGrade") or "").strip()
                    to_tp = safe_float(row.get("currentPriceTarget"))
                    from_tp = safe_float(row.get("priorPriceTarget"))
                    if to_tp is not None and to_tp <= 0:
                        to_tp = None
                    if from_tp is not None and from_tp <= 0:
                        from_tp = None

                    dedup_k = (dt_iso[:7], firm.lower()[:14], round(to_tp or 0))
                    if dedup_k in seen_keys:
                        continue
                    seen_keys.add(dedup_k)

                    act_lbl, sc, rationale, tp_chg, up_pct, tier1 = _score_analyst_recommendation(
                        firm, act_raw, from_g, to_g, from_tp, to_tp, price_now=price_now
                    )
                    to_fr = _translate_grade_fr(to_g)
                    from_fr = _translate_grade_fr(from_g)

                    tp_txt = ""
                    if from_tp and to_tp and abs(to_tp - from_tp) > 0.01:
                        tp_txt = f" • Objectif {from_tp:.2f} → {to_tp:.2f} {curr}"
                    elif to_tp:
                        tp_txt = f" • Objectif {to_tp:.2f} {curr}"
                    grade_txt = f"{from_fr} → {to_fr}" if (from_fr and to_fr and from_fr != to_fr) else (to_fr or "Suivi")
                    title = f"{firm} : {act_lbl} ({grade_txt}){tp_txt}"

                    bullets = [
                        f"Maison d'analyse : {firm}{' (Tier-1)' if tier1 else ''}",
                        f"Action / Opinion : {act_lbl} — {grade_txt}",
                    ]
                    if from_tp and to_tp:
                        chg_s = f" ({'+' if (tp_chg or 0) > 0 else ''}{tp_chg:.1f}%)" if tp_chg is not None else ""
                        bullets.append(f"Objectif de cours révisé : de {from_tp:.2f} à {to_tp:.2f} {curr}{chg_s}")
                    elif to_tp:
                        bullets.append(f"Objectif de cours fixé : {to_tp:.2f} {curr}")
                    if up_pct is not None and price_now:
                        bullets.append(f"Écart vs cours actuel ({price_now:.2f} {curr}) : {'+' if up_pct > 0 else ''}{up_pct:.1f}%")

                    content = (
                        f"Le {dt_iso}, le bureau d'analyse {firm} a publié une note « {act_lbl} » sur {name} "
                        f"avec une recommandation {grade_txt}."
                        + (f" L'objectif de cours est ajusté de {from_tp:.2f} à {to_tp:.2f} {curr} ({'+' if (tp_chg or 0) > 0 else ''}{tp_chg:.1f}%)." if (from_tp and to_tp and tp_chg is not None)
                           else (f" L'objectif de cours est établi à {to_tp:.2f} {curr}." if to_tp else ""))
                        + (f" Cela représente un écart de {'+' if up_pct > 0 else ''}{up_pct:.1f}% par rapport au cours actuel." if up_pct is not None else "")
                    )
                    yf_url = f"https://finance.yahoo.com/quote/{urllib.parse.quote(ysym)}/analysis/" if ysym else ""
                    slug = re.sub(r"[^a-z0-9]", "", f"{firm}_{act_lbl}_{to_g}".lower())[:28]
                    items.append({
                        "id": f"rec_{dt_iso}_{slug}",
                        "item_type": "recommendation",
                        "title": title,
                        "summary": f"{act_lbl} : {grade_txt}{tp_txt}" + (f" ({'+' if up_pct > 0 else ''}{up_pct:.1f}% vs cours)" if up_pct is not None else ""),
                        "content": content,
                        "highlights": bullets,
                        "impact_rationale": rationale,
                        "source": firm,
                        "url": yf_url,
                        "date": dt_iso,
                        "category": "Recommandations",
                        "score": sc,
                        "sources_count": 1,
                        "ai_scored": False,
                        "rec_meta": {
                            "firm": firm, "action": act_raw, "action_label": act_lbl,
                            "from_grade": from_fr or None, "to_grade": to_fr or None,
                            "from_target": round(from_tp, 2) if from_tp else None,
                            "to_target": round(to_tp, 2) if to_tp else None,
                            "target_change_pct": tp_chg, "upside_pct": up_pct,
                            "currency": curr, "tier1": tier1,
                        },
                    })
                    if len(items) >= max_items:
                        break
        except Exception:
            pass

    # 2) Finnhub upgrade-downgrade (US, filtré 90 jours)
    api_key = os.environ.get("FINNHUB_API_KEY", "").strip()
    if api_key and ysym and "." not in ysym and len(items) < max_items and _API_QUOTA["finnhub"] < 55:
        try:
            _API_QUOTA["finnhub"] += 1
            url = f"https://finnhub.io/api/v1/stock/upgrade-downgrade?symbol={urllib.parse.quote(ysym)}&token={urllib.parse.quote(api_key)}"
            rows = _http_get_json_custom(url, timeout=7)
            if isinstance(rows, list):
                for r in rows[:20]:
                    firm = str(r.get("company") or "").strip()
                    dt_iso = str(r.get("gradeTime") or "")[:10]
                    if not firm or not dt_iso or dt_iso < cutoff_iso:
                        continue
                    dedup_k = (dt_iso[:7], firm.lower()[:14], 0)
                    if dedup_k in seen_keys:
                        continue
                    seen_keys.add(dedup_k)
                    act_raw = str(r.get("action") or "").strip()
                    to_g = str(r.get("toGrade") or "").strip()
                    from_g = str(r.get("fromGrade") or "").strip()
                    act_lbl, sc, rationale, tp_chg, up_pct, tier1 = _score_analyst_recommendation(
                        firm, act_raw, from_g, to_g, None, None, price_now=price_now
                    )
                    to_fr = _translate_grade_fr(to_g)
                    from_fr = _translate_grade_fr(from_g)
                    grade_txt = f"{from_fr} → {to_fr}" if (from_fr and to_fr and from_fr != to_fr) else (to_fr or "Suivi")
                    slug = re.sub(r"[^a-z0-9]", "", f"{firm}_{act_lbl}_{to_g}".lower())[:28]
                    items.append({
                        "id": f"recfh_{dt_iso}_{slug}",
                        "item_type": "recommendation",
                        "title": f"{firm} : {act_lbl} ({grade_txt})",
                        "summary": f"{act_lbl} sur {name} : {grade_txt}.",
                        "content": f"Le {dt_iso}, {firm} a émis une révision « {act_lbl} » sur {name} ({grade_txt}).",
                        "highlights": [f"Maison d'analyse : {firm}{' (Tier-1)' if tier1 else ''}", f"Action / Opinion : {act_lbl} — {grade_txt}"],
                        "impact_rationale": rationale,
                        "source": firm,
                        "url": f"https://finance.yahoo.com/quote/{urllib.parse.quote(ysym)}/analysis/",
                        "date": dt_iso,
                        "category": "Recommandations",
                        "score": sc,
                        "sources_count": 1,
                        "ai_scored": False,
                        "rec_meta": {
                            "firm": firm, "action": act_raw, "action_label": act_lbl,
                            "from_grade": from_fr or None, "to_grade": to_fr or None,
                            "from_target": None, "to_target": None, "target_change_pct": None,
                            "upside_pct": None, "currency": curr, "tier1": tier1,
                        },
                    })
                    if len(items) >= max_items:
                        break
        except Exception:
            pass

    # 3) FMP optionnel (couvre aussi Europe/PEA si FMP_API_KEY)
    if len(items) < max_items:
        for fmp_it in _fetch_fmp_analyst_recommendations(ysym, name, currency, price_now=price_now, cutoff_iso=cutoff_iso, max_items=max_items - len(items)):
            dk = (fmp_it["date"][:7], fmp_it["source"].lower()[:14], 0)
            if dk not in seen_keys:
                seen_keys.add(dk)
                items.append(fmp_it)

    # 4) SYSTÉMATIQUE : Google News RSS analystes (when:90d, FR + EN : Zonebourse, Boursier, Investing, MarketBeat, Benzinga, TipRanks, Cercle Finance...)
    if len(items) < max_items:
        rss_recs = []
        rss_recs.extend(_fetch_google_news_rss(name, ysym, lang="fr", max_items=7, query_mode="analyst", when_str="90d"))
        rss_recs.extend(_fetch_google_news_rss(name, ysym, lang="en", max_items=7, query_mode="analyst", when_str="90d"))
        rss_recs.sort(key=lambda x: str(x.get("date") or ""), reverse=True)
        for raw_r in rss_recs:
            dt_iso = str(raw_r.get("date") or "")[:10]
            if not dt_iso or dt_iso < cutoff_iso:
                continue
            if not _is_relevant_to_stock(raw_r.get("title", ""), raw_r.get("summary", ""), name, ysym):
                continue
            parsed = _parse_analyst_rec_from_article(
                raw_r.get("title", ""), raw_r.get("summary", ""),
                raw_r.get("source", ""), raw_r.get("url", ""),
                dt_iso, name, curr, price_now=price_now
            )
            if not parsed:
                continue
            rm = parsed.get("rec_meta") or {}
            dk = (dt_iso[:7], str(rm.get("firm") or parsed["source"]).lower()[:14], round(rm.get("to_target") or 0))
            if dk in seen_keys:
                continue
            # Evite aussi les doublons quasi-identiques sur le titre
            ptoks = _title_tokens(parsed["title"])
            if any(len(ptoks & _title_tokens(ex["title"])) / max(1, len(ptoks | _title_tokens(ex["title"]))) >= 0.50 for ex in items):
                continue
            seen_keys.add(dk)
            items.append(parsed)
            if len(items) >= max_items:
                break

    items.sort(key=lambda x: str(x.get("date") or ""), reverse=True)
    return items[:max_items]


def _fmt_money_m_fr(val_m, curr):
    if val_m is None:
        return "N/A"
    av = abs(val_m)
    sign = "-" if val_m < 0 else ""
    if av >= 1000:
        return f"{sign}{av/1000:.2f}".replace(".", ",") + f" Md {curr}"
    return f"{sign}{av:.1f}".replace(".", ",") + f" M {curr}"


def _extract_pros_cons_from_text(title, summary="", category="Communication", score=0.0):
    """Extrait automatiquement des points positifs (pros) et négatifs/vigilances (cons) depuis le texte d'un transcript/communiqué."""
    txt = f"{title or ''} {summary or ''}".lower()
    pros = []
    cons = []

    pos_rules = [
        ("Croissance / Demande", ["strong demand", "forte demande", "strong growth", "forte croissance", "accelerates", "accélère", "record revenue", "chiffre d'affaires record", "beats", "dépasse les attentes", "surperformance"]),
        ("Perspectives / Guidance relevées", ["raises guidance", "raises outlook", "relève ses objectifs", "relève sa guidance", "upgraded outlook", "ambitious target", "plan stratégique", "feuille de route", "long-term target", "objectifs moyen terme"]),
        ("Marges / Rentabilité / Cash", ["margin expansion", "hausse des marges", "amélioration de la marge", "strong fcf", "free cash flow", "bénéfice en hausse", "profit jumps", "operating leverage", "levier opérationnel"]),
        ("Innovation / IA / Nouveaux produits", ["ai ", "artificial intelligence", "intelligence artificielle", "new product", "nouveau produit", "launch", "lancement", "breakthrough", "next-gen", "nouvelle génération", "roadmap"]),
        ("Carnet / Contrats / Partenariats", ["backlog", "carnet", "contract", "contrat", "partnership", "partenariat", "deal", "awarded", "remporte"]),
        ("Retour aux actionnaires", ["buyback", "rachat d'actions", "dividend", "dividende", "capital return"]),
    ]
    neg_rules = [
        ("Perspectives prudentes / Guidance abaissée", ["cuts guidance", "lowers guidance", "abaisse ses objectifs", "profit warning", "avertissement", "cautious", "prudent", "soft outlook", "guidance décevante"]),
        ("Pression sur les marges / Coûts", ["margin pressure", "margin squeeze", "pression sur les marges", "higher costs", "hausse des coûts", "capex surge", "investissements lourds", "inflation"]),
        ("Ralentissement / Demande modérée", ["slowdown", "ralentissement", "weak demand", "demande faible", "misses", "déçoit", "inférieur aux attentes", "decline", "baisse du ca"]),
        ("Risques macro / Tarifs / Réglementation", ["tariff", "tarifs douaniers", "geopolitical", "géopolitique", "export ban", "china risk", "regulator", "antitrust", "headwind", "vents contraires", "uncertainty", "incertitude"]),
        ("Retards / Exécution / Concurrence", ["delay", "retard", "competition", "concurrence", "pricing pressure", "guerre des prix", "supply chain", "restructuring", "layoffs"]),
    ]

    for lbl, kws in pos_rules:
        hits = [k for k in kws if k in txt]
        if hits:
            pros.append(f"{lbl} : signal positif détecté ({', '.join(hits[:2])}).")
    for lbl, kws in neg_rules:
        hits = [k for k in kws if k in txt]
        if hits:
            cons.append(f"{lbl} : point de vigilance ({', '.join(hits[:2])}).")

    if not pros:
        if score >= 1.0:
            pros.append(f"Tonalité globale constructive relevée lors de cette prise de parole ({category}).")
        else:
            pros.append("Communication transparente auprès du marché permettant d'affiner la visibilité opérationnelle.")
    if not cons:
        if score <= -1.0:
            cons.append("Réaction ou tonalité prudente nécessitant un suivi sur les prochains trimestres.")
        else:
            cons.append("Aucun signal d'alerte majeur détecté dans les extraits publiés ; vérifier les objectifs chiffrés dans la source.")

    return pros[:3], cons[:3]


def _fetch_earnings_events(tk, mic_ticker, ysym, name, currency, price_now=None, sec_8k_items=None, media_items=None, max_items=5):
    """
    Récupère UNIQUEMENT les résultats récents (trimestriels de l'année en cours + rapport annuel N-1/N, zéro 2020/2021).
    Corrige l'extraction quarterly_income_stmt + ajoute les transcripts d'earnings calls récents + pros/cons structurés.
    """
    items = []
    curr = currency or "USD"
    now_dt = datetime.now(timezone.utc)
    now_ts = pd.Timestamp.now(tz="UTC")
    cur_year = now_dt.year
    # Trimestriel : année en cours (ou 12 derniers mois si début d'année Jan-Mar)
    q_cutoff_iso = f"{cur_year - 1}-10-01" if now_dt.month <= 3 else f"{cur_year}-01-01"
    # Annuel (rapport annuel FY N-1 publié en N ou FY N) : année précédente autorisée
    ann_cutoff_iso = f"{cur_year - 1}-01-01"

    # 1) Extraction des trimestres publiés depuis quarterly_income_stmt (BUG CORRIGÉ : utilise _stmt_val / find_row)
    q_fin = []
    if tk is not None:
        try:
            qis = tk.quarterly_income_stmt
            if qis is not None and hasattr(qis, "empty") and not qis.empty:
                cols = sorted(list(qis.columns), reverse=True)
                for c in cols:
                    rev = _stmt_val(qis, c, ["Total Revenue", "Operating Revenue", "Revenue"])
                    op_inc = _stmt_val(qis, c, ["Operating Income", "Total Operating Income As Reported", "EBIT"])
                    ni = _stmt_val(qis, c, ["Net Income", "Net Income Common Stockholders", "Net Income Continuous Operations"])
                    if rev is None and ni is None:
                        continue
                    try:
                        dt_str = pd.Timestamp(c).strftime("%Y-%m-%d")
                    except Exception:
                        dt_str = str(c)[:10]
                    q_fin.append({
                        "date": dt_str,
                        "rev_m": round(rev / 1e6, 1) if rev is not None else None,
                        "op_m": round(op_inc / 1e6, 1) if op_inc is not None else None,
                        "ni_m": round(ni / 1e6, 1) if ni is not None else None,
                        "op_margin": round((op_inc / rev) * 100.0, 1) if (op_inc is not None and rev and rev > 0) else None,
                        "net_margin": round((ni / rev) * 100.0, 1) if (ni is not None and rev and rev > 0) else None,
                    })
        except Exception:
            pass

    # Calcule YoY (N vs N-4 trimestres) sur CA et marge opé.
    for idx_q, q in enumerate(q_fin):
        if idx_q + 4 < len(q_fin):
            prev = q_fin[idx_q + 4]
            if q["rev_m"] and prev["rev_m"] and prev["rev_m"] > 0:
                q["rev_yoy"] = round(((q["rev_m"] - prev["rev_m"]) / prev["rev_m"]) * 100.0, 1)
            if q["op_margin"] is not None and prev["op_margin"] is not None:
                q["op_margin_delta"] = round(q["op_margin"] - prev["op_margin"], 1)

    # 2) Extraction des dates & surprises EPS publiées — STRICTEMENT FILTRÉES SUR L'ANNÉE EN COURS (zéro 2020/2021 !)
    ep_rows = []
    if tk is not None:
        try:
            ed = tk.earnings_dates
            if ed is not None and hasattr(ed, "empty") and not ed.empty:
                for idx_dt, row in ed.sort_index(ascending=False).iterrows():
                    try:
                        ts = pd.Timestamp(idx_dt)
                        ts = ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
                    except Exception:
                        continue
                    if ts > now_ts:
                        continue
                    dt_iso = ts.strftime("%Y-%m-%d")
                    if dt_iso < q_cutoff_iso:
                        continue
                    eps_act = safe_float(row.get("Reported EPS"))
                    eps_est = safe_float(row.get("EPS Estimate"))
                    surp = safe_float(row.get("Surprise(%)"))
                    if eps_act is None and eps_est is None:
                        continue
                    if surp is None and eps_act is not None and eps_est is not None and abs(eps_est) > 1e-6:
                        surp = round(((eps_act - eps_est) / abs(eps_est)) * 100.0, 2)
                    ep_rows.append({
                        "date": dt_iso,
                        "eps_actual": round(eps_act, 2) if eps_act is not None else None,
                        "eps_est": round(eps_est, 2) if eps_est is not None else None,
                        "surprise_pct": round(surp, 1) if surp is not None else None,
                    })
                    if len(ep_rows) >= 4:
                        break
        except Exception:
            pass

    if not ep_rows and tk is not None:
        try:
            eh = tk.earnings_history
            if eh is not None and hasattr(eh, "empty") and not eh.empty:
                for idx_dt, row in eh.sort_index(ascending=False).iterrows():
                    # yfinance earnings_history peut indexer par date OU par entier avec colonne 'quarter'
                    raw_d = row.get("quarter") if (hasattr(row, "get") and row.get("quarter") is not None) else idx_dt
                    try:
                        dt_iso = pd.Timestamp(raw_d).strftime("%Y-%m-%d")
                    except Exception:
                        dt_iso = str(raw_d)[:10]
                    if len(dt_iso) != 10 or not dt_iso[:4].isdigit() or dt_iso < q_cutoff_iso or dt_iso > now_dt.strftime("%Y-%m-%d"):
                        continue
                    eps_act = safe_float(row.get("epsActual"))
                    eps_est = safe_float(row.get("epsEstimate"))
                    surp = safe_float(row.get("surprisePercent"))
                    if surp is not None and abs(surp) <= 2.5:
                        surp = round(surp * 100.0, 1)
                    if eps_act is None and eps_est is None:
                        continue
                    ep_rows.append({
                        "date": dt_iso,
                        "eps_actual": round(eps_act, 2) if eps_act is not None else None,
                        "eps_est": round(eps_est, 2) if eps_est is not None else None,
                        "surprise_pct": round(surp, 1) if surp is not None else None,
                    })
                    if len(ep_rows) >= 4:
                        break
        except Exception:
            pass

    # Fallback européen/international si pas de surprise EPS mais quarterly_income_stmt récent disponible
    if not ep_rows and q_fin:
        for q in q_fin:
            if q["date"] >= q_cutoff_iso:
                ep_rows.append({"date": q["date"], "eps_actual": None, "eps_est": None, "surprise_pct": None})
            if len(ep_rows) >= 4:
                break

    # 3) Collecte des transcripts d'earnings calls récents (when:1y) pour enrichir liens & résumés
    transcript_articles = []
    transcript_articles.extend(_fetch_google_news_rss(name, ysym, lang="en", max_items=5, query_mode="earnings", when_str="1y"))
    transcript_articles.extend(_fetch_google_news_rss(name, ysym, lang="fr", max_items=4, query_mode="earnings", when_str="1y"))

    ref_links = []
    for s8 in (sec_8k_items or []):
        if s8.get("hint_cat") == "Résultats & Guidance" and s8.get("url") and str(s8.get("date", "")) >= ann_cutoff_iso:
            ref_links.append((s8.get("date", ""), s8.get("url", ""), s8.get("title", ""), s8.get("summary", ""), s8.get("source", "SEC 8-K")))
    for md in (transcript_articles + (media_items or [])):
        dt_m = str(md.get("date") or "")[:10]
        if dt_m < ann_cutoff_iso:
            continue
        t_low = str(md.get("title") or "").lower()
        if any(k in t_low for k in ("earnings", "transcript", "résultats", "q1", "q2", "q3", "q4", "s1", "s2", "quarterly", "trimestriel", "annual results", "comptes annuels")) and md.get("url"):
            ref_links.append((dt_m, md.get("url", ""), md.get("title", ""), md.get("summary", ""), md.get("source", "Presse")))

    # 4) Construction des fiches Earnings trimestrielles (année en cours)
    used_ref_urls = set()
    for idx_e, ep in enumerate(ep_rows[:4]):
        dt_iso = ep["date"]
        try:
            dt_obj = datetime.strptime(dt_iso, "%Y-%m-%d")
            q_num = (dt_obj.month - 1) // 3 + 1
            q_label = f"T{q_num} {dt_obj.year}"
        except Exception:
            dt_obj = None
            q_label = dt_iso[:7]

        # Appariement au trimestre comptable le plus proche
        q_match = None
        if q_fin and dt_obj:
            best_diff = 999
            for q in q_fin:
                try:
                    qd = datetime.strptime(q["date"], "%Y-%m-%d")
                    diff = (dt_obj - qd).days
                    if -15 <= diff <= 105 and abs(diff) < best_diff:
                        best_diff = abs(diff)
                        q_match = q
                except Exception:
                    pass
        if q_match is None and idx_e < len(q_fin) and q_fin[idx_e]["date"] >= ann_cutoff_iso:
            q_match = q_fin[idx_e]

        best_url = f"https://finance.yahoo.com/quote/{urllib.parse.quote(ysym)}/financials/" if ysym else ""
        best_src = "Earnings / Yahoo Finance"
        matched_headline = ""
        matched_summary = ""
        if dt_obj:
            best_ldiff = 18
            for r_dt, r_url, r_tit, r_sum, r_src in ref_links:
                try:
                    rd = datetime.strptime(r_dt[:10], "%Y-%m-%d")
                    d_abs = abs((dt_obj - rd).days)
                    # Priorité aux transcripts réels s'ils sont dans la fenêtre
                    is_tr = "transcript" in r_tit.lower() or "earnings call" in r_tit.lower()
                    eff_diff = d_abs - (4 if is_tr else 0)
                    if d_abs <= 18 and eff_diff < best_ldiff:
                        best_ldiff = eff_diff
                        best_url = r_url
                        best_src = f"Earnings • {r_src}"
                        matched_headline = r_tit
                        matched_summary = r_sum
                except Exception:
                    pass
        if best_url:
            used_ref_urls.add(best_url)

        score = 0.0
        rationale_parts = []
        highlights = []
        pros = []
        cons = []

        surp = ep.get("surprise_pct")
        eps_a = ep.get("eps_actual")
        eps_e = ep.get("eps_est")
        if surp is not None:
            s_pts = 4.00 if surp >= 15 else 3.00 if surp >= 8 else 2.00 if surp >= 3 else 1.00 if surp >= 0.5 else (0.20 if surp > -0.5 else (-1.20 if surp > -3 else -2.50 if surp > -8 else -4.00 if surp > -15 else -5.50))
            score += s_pts
            rationale_parts.append(f"Surprise BNPA {'+' if surp > 0 else ''}{surp:.1f}% ({'+' if s_pts >= 0 else ''}{s_pts:.2f})")
            if eps_a is not None and eps_e is not None:
                verdict_e = "au-dessus" if surp >= 0.5 else ("en dessous" if surp <= -0.5 else "en ligne avec")
                line_e = f"BNPA (EPS) publié : {eps_a:.2f} {curr} vs {eps_e:.2f} {curr} attendu ({verdict_e} du consensus, {'+' if surp > 0 else ''}{surp:.1f}%)."
                highlights.append(line_e)
                if surp >= 0.5:
                    pros.append(f"Bénéfice supérieur aux attentes (+{surp:.1f}% vs consensus, {eps_a:.2f} {curr}).")
                elif surp <= -0.5:
                    cons.append(f"Bénéfice inférieur au consensus ({surp:.1f}%, {eps_a:.2f} vs {eps_e:.2f} {curr}).")
                else:
                    pros.append(f"BNPA parfaitement en ligne avec les attentes ({eps_a:.2f} {curr}).")
        elif eps_a is not None:
            highlights.append(f"BNPA (EPS) publié : {eps_a:.2f} {curr}.")

        rev_m = q_match.get("rev_m") if q_match else None
        rev_yoy = q_match.get("rev_yoy") if q_match else None
        op_m = q_match.get("op_margin") if q_match else None
        op_d = q_match.get("op_margin_delta") if q_match else None
        nm = q_match.get("net_margin") if q_match else None

        if rev_m is not None:
            yoy_txt = f" ({'+' if rev_yoy > 0 else ''}{rev_yoy:.1f}% sur 1 an)" if rev_yoy is not None else ""
            highlights.append(f"Chiffre d'affaires : {_fmt_money_m_fr(rev_m, curr)}{yoy_txt}.")
        if rev_yoy is not None:
            r_pts = 2.00 if rev_yoy >= 25 else 1.20 if rev_yoy >= 12 else 0.50 if rev_yoy >= 4 else (0.0 if rev_yoy >= 0 else (-0.80 if rev_yoy >= -5 else -1.80))
            score += r_pts
            rationale_parts.append(f"CA YoY {'+' if rev_yoy > 0 else ''}{rev_yoy:.1f}% ({'+' if r_pts >= 0 else ''}{r_pts:.2f})")
            if rev_yoy >= 5:
                pros.append(f"Dynamique commerciale solide : CA de {_fmt_money_m_fr(rev_m, curr)} (+{rev_yoy:.1f}% YoY).")
            elif rev_yoy < 0:
                cons.append(f"Contraction du chiffre d'affaires sur 1 an ({rev_yoy:.1f}% YoY).")
            else:
                cons.append(f"Croissance du chiffre d'affaires modérée (+{rev_yoy:.1f}% YoY).")

        if op_m is not None or nm is not None:
            m_bits = []
            if op_m is not None:
                d_txt = f" ({'+' if op_d > 0 else ''}{op_d:.1f} pt YoY)" if op_d is not None else ""
                m_bits.append(f"Marge opérationnelle : {op_m:.1f}%{d_txt}")
            if nm is not None:
                m_bits.append(f"Marge nette : {nm:.1f}%")
            highlights.append(" • ".join(m_bits) + ".")
        if op_d is not None:
            m_pts = 0.80 if op_d >= 1.5 else 0.30 if op_d >= 0.3 else (-0.50 if op_d <= -0.3 and op_d > -1.5 else (-1.30 if op_d <= -1.5 else 0.0))
            if abs(m_pts) > 0:
                score += m_pts
                rationale_parts.append(f"Marge opé. {'+' if op_d > 0 else ''}{op_d:.1f} pt ({'+' if m_pts >= 0 else ''}{m_pts:.2f})")
            if op_d >= 0.3:
                pros.append(f"Expansion de la marge opérationnelle ({op_m:.1f}%, +{op_d:.1f} pt YoY).")
            elif op_d <= -0.3:
                cons.append(f"Érosion de la marge opérationnelle ({op_m:.1f}%, {op_d:.1f} pt YoY).")
        elif op_m is not None and op_m >= 20:
            pros.append(f"Marge opérationnelle élevée ({op_m:.1f}%).")
        elif op_m is not None and op_m < 5:
            cons.append(f"Marge opérationnelle faible ({op_m:.1f}%).")

        hl_low = f"{matched_headline} {matched_summary}".lower()
        if any(k in hl_low for k in ("raises guidance", "raises outlook", "relève ses objectifs", "relève sa guidance", "hikes outlook")):
            score += 1.50
            rationale_parts.append("Guidance relevée (+1.50)")
            pros.append(f"Perspectives / Guidance relevées ({matched_headline}).")
        elif any(k in hl_low for k in ("cuts guidance", "lowers guidance", "profit warning", "abaisse ses objectifs", "abaisse sa guidance")):
            score -= 2.50
            rationale_parts.append("Guidance abaissée (-2.50)")
            cons.append(f"Alerte ou guidance revue en baisse ({matched_headline}).")

        if not pros:
            pros.append("Publication trimestrielle sans rupture négative majeure détectée.")
        if not cons:
            cons.append("Vérifier les commentaires de guidance et la génération de FCF dans le transcript complet.")

        score = _snap_01(score, -8.00, 8.00)
        if not rationale_parts:
            rationale_parts.append("Publication trimestrielle enregistrée (+0.20)")
            score = 0.20

        surp_lbl = ""
        if surp is not None:
            surp_lbl = f" — Beat {'+' if surp > 0 else ''}{surp:.1f}%" if surp >= 0.5 else (f" — Miss {surp:.1f}%" if surp <= -0.5 else " — En ligne")
        elif rev_yoy is not None:
            surp_lbl = f" — CA {'+' if rev_yoy > 0 else ''}{rev_yoy:.1f}% YoY"

        title = f"Résultats {q_label}{surp_lbl}"
        summary_bits = []
        if eps_a is not None and eps_e is not None:
            summary_bits.append(f"BNPA {eps_a:.2f} vs {eps_e:.2f} {curr}")
        if rev_m is not None:
            summary_bits.append(f"CA {_fmt_money_m_fr(rev_m, curr)}" + (f" ({'+' if rev_yoy > 0 else ''}{rev_yoy:.1f}%)" if rev_yoy is not None else ""))
        if op_m is not None:
            summary_bits.append(f"Marge opé. {op_m:.1f}%")
        summary = " • ".join(summary_bits) if summary_bits else f"Publication des résultats trimestriels {q_label} de {name}."
        content = f"Publication des résultats {q_label} de {name} ({dt_iso}). " + (matched_summary or " ".join(highlights[:3]))

        items.append({
            "id": f"earn_{dt_iso}_{re.sub(r'[^a-z0-9]', '', q_label.lower())}",
            "item_type": "earnings",
            "title": title,
            "summary": summary,
            "content": content,
            "highlights": highlights,
            "pros": pros[:3],
            "cons": cons[:3],
            "impact_rationale": " • ".join(rationale_parts),
            "source": best_src,
            "url": best_url,
            "date": dt_iso,
            "category": "Résultats & Guidance",
            "score": score,
            "sources_count": 1,
            "ai_scored": False,
            "earnings_meta": {
                "quarter_label": q_label, "eps_actual": eps_a, "eps_est": eps_e, "surprise_pct": surp,
                "rev_m": rev_m, "rev_yoy_pct": rev_yoy, "op_margin_pct": op_m,
                "op_margin_delta": op_d, "net_margin_pct": nm, "currency": curr,
            },
        })

    # 5) Ajout du Rapport Annuel (FY N-1 ou FY N) depuis tk.financials si récent (>= cur_year - 1)
    if tk is not None:
        try:
            fin = tk.financials
            if fin is not None and hasattr(fin, "empty") and not fin.empty:
                ann_cols = sorted(list(fin.columns), reverse=True)
                if ann_cols:
                    c0 = ann_cols[0]
                    fy_yr = c0.year if hasattr(c0, "year") else int(str(c0)[:4])
                    if fy_yr >= cur_year - 1:
                        rev0 = _stmt_val(fin, c0, ["Total Revenue", "Operating Revenue", "Revenue"])
                        op0 = _stmt_val(fin, c0, ["Operating Income", "Total Operating Income As Reported", "EBIT"])
                        ni0 = _stmt_val(fin, c0, ["Net Income", "Net Income Common Stockholders"])
                        rev1 = _stmt_val(fin, ann_cols[1], ["Total Revenue", "Operating Revenue", "Revenue"]) if len(ann_cols) > 1 else None
                        op1 = _stmt_val(fin, ann_cols[1], ["Operating Income", "Total Operating Income As Reported", "EBIT"]) if len(ann_cols) > 1 else None
                        if rev0 is not None or ni0 is not None:
                            rev_m = round(rev0 / 1e6, 1) if rev0 is not None else None
                            rev_yoy = round(((rev0 - rev1) / rev1) * 100.0, 1) if (rev0 and rev1 and rev1 > 0) else None
                            op_m = round((op0 / rev0) * 100.0, 1) if (op0 is not None and rev0 and rev0 > 0) else None
                            op_prev = round((op1 / rev1) * 100.0, 1) if (op1 is not None and rev1 and rev1 > 0) else None
                            op_d = round(op_m - op_prev, 1) if (op_m is not None and op_prev is not None) else None
                            nm = round((ni0 / rev0) * 100.0, 1) if (ni0 is not None and rev0 and rev0 > 0) else None
                            dt_ann = pd.Timestamp(c0).strftime("%Y-%m-%d")
                            # Score & pros/cons rapport annuel
                            sc_a = 0.0
                            rat_a, pros_a, cons_a, hl_a = [], [], [], []
                            if rev_m is not None:
                                hl_a.append(f"CA annuel FY{fy_yr} : {_fmt_money_m_fr(rev_m, curr)}" + (f" ({'+' if rev_yoy > 0 else ''}{rev_yoy:.1f}% YoY)." if rev_yoy is not None else "."))
                            if rev_yoy is not None:
                                r_pts = 2.50 if rev_yoy >= 20 else 1.50 if rev_yoy >= 10 else 0.80 if rev_yoy >= 4 else (0.0 if rev_yoy >= 0 else -1.50)
                                sc_a += r_pts
                                rat_a.append(f"CA annuel {'+' if rev_yoy > 0 else ''}{rev_yoy:.1f}% ({'+' if r_pts >= 0 else ''}{r_pts:.2f})")
                                if rev_yoy >= 5:
                                    pros_a.append(f"Croissance annuelle robuste du CA (+{rev_yoy:.1f}% sur FY{fy_yr}).")
                                elif rev_yoy < 0:
                                    cons_a.append(f"Recul du chiffre d'affaires annuel ({rev_yoy:.1f}% sur FY{fy_yr}).")
                            if op_m is not None:
                                hl_a.append(f"Marge opérationnelle FY{fy_yr} : {op_m:.1f}%" + (f" ({'+' if op_d > 0 else ''}{op_d:.1f} pt)." if op_d is not None else "."))
                                if op_d is not None:
                                    m_pts = 1.00 if op_d >= 1.5 else 0.50 if op_d >= 0.3 else (-0.80 if op_d <= -0.3 else 0.0)
                                    if abs(m_pts) > 0:
                                        sc_a += m_pts
                                        rat_a.append(f"Marge opé. {'+' if op_d > 0 else ''}{op_d:.1f} pt ({'+' if m_pts >= 0 else ''}{m_pts:.2f})")
                                    if op_d >= 0.3:
                                        pros_a.append(f"Amélioration de la rentabilité opérationnelle ({op_m:.1f}%, +{op_d:.1f} pt).")
                                    elif op_d <= -0.3:
                                        cons_a.append(f"Pression sur la marge opérationnelle ({op_m:.1f}%, {op_d:.1f} pt).")
                            if not pros_a:
                                pros_a.append(f"Clôture annuelle FY{fy_yr} publiée avec socle financier établi.")
                            if not cons_a:
                                cons_a.append("Comparer la trajectoire annuelle aux objectifs moyen terme de la direction.")
                            sc_a = _snap_01(sc_a or 0.50, -6.00, 6.00)
                            items.append({
                                "id": f"earn_fy_{fy_yr}",
                                "item_type": "earnings",
                                "title": f"Rapport Annuel FY{fy_yr}" + (f" — CA {'+' if rev_yoy > 0 else ''}{rev_yoy:.1f}%" if rev_yoy is not None else ""),
                                "summary": f"Exercice FY{fy_yr} : CA {_fmt_money_m_fr(rev_m, curr)}" + (f" ({'+' if rev_yoy > 0 else ''}{rev_yoy:.1f}%)" if rev_yoy is not None else "") + (f" • Marge opé. {op_m:.1f}%" if op_m is not None else ""),
                                "content": f"Synthèse du rapport annuel FY{fy_yr} de {name} (clôture {dt_ann}). " + " ".join(hl_a),
                                "highlights": hl_a,
                                "pros": pros_a[:3],
                                "cons": cons_a[:3],
                                "impact_rationale": " • ".join(rat_a) or "Rapport annuel consolidé (+0.50)",
                                "source": "Rapport Annuel / Yahoo Finance",
                                "url": f"https://finance.yahoo.com/quote/{urllib.parse.quote(ysym)}/financials/" if ysym else "",
                                "date": dt_ann,
                                "category": "Résultats & Guidance",
                                "score": sc_a,
                                "sources_count": 1,
                                "ai_scored": False,
                                "earnings_meta": {
                                    "quarter_label": f"FY{fy_yr}", "eps_actual": None, "eps_est": None, "surprise_pct": None,
                                    "rev_m": rev_m, "rev_yoy_pct": rev_yoy, "op_margin_pct": op_m,
                                    "op_margin_delta": op_d, "net_margin_pct": nm, "currency": curr,
                                },
                            })
        except Exception:
            pass

    # 6) Ajout d'un transcript récent d'Earnings Call si disponible et non déjà rattaché
    for tr in transcript_articles:
        dt_t = str(tr.get("date") or "")[:10]
        if dt_t < q_cutoff_iso or tr.get("url") in used_ref_urls:
            continue
        if not _is_relevant_to_stock(tr.get("title", ""), tr.get("summary", ""), name, ysym) or _is_junk_or_roundup(tr.get("title", ""), tr.get("summary", "")):
            continue
        t_low = str(tr.get("title") or "").lower()
        if not any(k in t_low for k in ("transcript", "earnings call", "conférence résultats", "résultats t1", "résultats t2", "résultats t3", "résultats t4", "résultats annuels", "q1 202", "q2 202", "q3 202", "q4 202", "update")):
            continue
        _, sc_t, rat_t = _classify_and_score_news_rule(tr.get("title", ""), tr.get("summary", ""), hint_cat="Résultats & Guidance")
        if abs(sc_t) < 0.25:
            continue
        pros_t, cons_t = _extract_pros_cons_from_text(tr.get("title", ""), tr.get("summary", ""), "Résultats & Guidance", sc_t)
        slug = re.sub(r"[^a-z0-9]", "", tr.get("title", "").lower())[:28]
        items.append({
            "id": f"tr_{dt_t}_{slug}",
            "item_type": "earnings_transcript",
            "title": tr["title"],
            "summary": tr.get("summary") or f"Compte-rendu / transcript résultats ({tr.get('source') or 'Presse'}).",
            "content": tr.get("summary") or f"Transcript / synthèse de conférence de résultats publié le {dt_t} par {tr.get('source') or 'la presse financière'} : « {tr['title']} ».",
            "highlights": [],
            "pros": pros_t,
            "cons": cons_t,
            "impact_rationale": rat_t,
            "source": f"Transcript • {tr.get('source') or 'Presse'}",
            "url": tr.get("url") or "",
            "date": dt_t,
            "category": "Résultats & Guidance",
            "score": sc_t,
            "sources_count": 1,
            "ai_scored": False,
        })
        if len(items) >= max_items + 2:
            break

    items.sort(key=lambda x: str(x.get("date") or ""), reverse=True)
    return items[:max_items + 2]


def _fetch_communication_events(name, ysym, sec_8k_items=None, max_items=6):
    """Récupère les conférences investisseurs, Capital Markets Days, Investor Days, Keynotes & présentations (année en cours / N-1)."""
    items = []
    now_dt = datetime.now(timezone.utc)
    cutoff_iso = (now_dt - pd.Timedelta(days=400)).strftime("%Y-%m-%d")

    raw_comm = []
    raw_comm.extend(_fetch_google_news_rss(name, ysym, lang="en", max_items=6, query_mode="communication", when_str="1y"))
    raw_comm.extend(_fetch_google_news_rss(name, ysym, lang="fr", max_items=5, query_mode="communication", when_str="1y"))

    # Ajoute les SEC 8-K Item 7.01 (Reg FD / Investor presentations) récents
    for s8 in (sec_8k_items or []):
        if s8.get("hint_cat") == "Communication" and str(s8.get("date") or "") >= cutoff_iso:
            raw_comm.append(s8)

    raw_comm.sort(key=lambda x: str(x.get("date") or ""), reverse=True)
    seen_toks = []
    for it in raw_comm:
        dt_iso = str(it.get("date") or "")[:10]
        if len(dt_iso) < 10 or dt_iso < cutoff_iso:
            continue
        title = str(it.get("title") or "").strip()
        summary = str(it.get("summary") or "").strip()
        if it.get("source") != "SEC 8-K":
            if not _is_relevant_to_stock(title, summary, name, ysym) or _is_junk_or_roundup(title, summary):
                continue
        low = f"{title} {summary}".lower()
        # Filtre anti-bruit : garde uniquement vraies conférences, CMD, Investor Days, Keynotes, présentations, AG, SEC 7.01
        comm_kws = (
            "investor day", "capital markets day", "journée investisseurs", "keynote", "fireside chat",
            "conference", "conférence", "presentation", "présentation", "strategic plan", "plan stratégique",
            "webcast", "annual meeting", "assemblée générale", "reg fd", "summit", "symposium",
            "gtc", "ces", "expo", "forum", "cmd"
        )
        if it.get("source") != "SEC 8-K" and not any(k in low for k in comm_kws):
            continue
        toks = _title_tokens(title)
        if not toks:
            continue
        if any(len(toks & prev) / max(1, len(toks | prev)) >= 0.50 for prev in seen_toks):
            continue
        seen_toks.append(toks)

        _, sc, rationale = _classify_and_score_news_rule(title, summary, hint_cat="Communication", hint_score=it.get("hint_score"))
        if abs(sc) < 0.25:
            # Une vraie conférence Investor Day / CMD / Keynote pertinente pour l'entreprise porte une visibilité stratégique minimale
            if any(k in low for k in ("investor day", "capital markets day", "plan stratégique", "strategic plan", "keynote", "reg fd")):
                sc = 0.80
                rationale = "Prise de parole stratégique investisseurs (visibilité feuille de route +0,80)"
            else:
                continue
        pros, cons = _extract_pros_cons_from_text(title, summary, "Communication", sc)

        # Détecte le type d'événement pour un badge clair
        ev_type = "Conférence / Présentation"
        if "investor day" in low or "journée investisseurs" in low:
            ev_type = "Investor Day"
        elif "capital markets day" in low or " cmd" in low:
            ev_type = "Capital Markets Day"
        elif "keynote" in low or "gtc" in low or "ces" in low:
            ev_type = "Keynote / Lancement"
        elif "fireside" in low:
            ev_type = "Fireside Chat"
        elif "reg fd" in low or it.get("source") == "SEC 8-K":
            ev_type = "Présentation SEC 8-K"
        elif "assemblée générale" in low or "annual meeting" in low:
            ev_type = "Assemblée Générale"

        slug = re.sub(r"[^a-z0-9]", "", title.lower())[:28]
        items.append({
            "id": f"comm_{dt_iso}_{slug}",
            "item_type": "communication",
            "event_type": ev_type,
            "title": title,
            "summary": summary or f"{ev_type} de {name} ({it.get('source') or 'Presse'}).",
            "content": summary or f"Intervention / présentation officielle ({ev_type}) de {name} relayée le {dt_iso} par {it.get('source') or 'la presse financière'} : « {title} ».",
            "highlights": [],
            "pros": pros,
            "cons": cons,
            "impact_rationale": rationale,
            "source": it.get("source") or "Conférence",
            "url": it.get("url") or "",
            "date": dt_iso,
            "category": "Communication",
            "score": sc,
            "sources_count": 1,
            "ai_scored": False,
        })
        if len(items) >= max_items:
            break
    return items


def _fetch_macro_events(name, ysym, max_items=6):
    """Récupère les news géopolitiques, macroéconomiques et stratégiques affectant directement la société (90 derniers jours)."""
    items = []
    cutoff_iso = (datetime.now(timezone.utc) - pd.Timedelta(days=120)).strftime("%Y-%m-%d")
    raw_macro = []
    raw_macro.extend(_fetch_google_news_rss(name, ysym, lang="en", max_items=6, query_mode="macro", when_str="90d"))
    raw_macro.extend(_fetch_google_news_rss(name, ysym, lang="fr", max_items=5, query_mode="macro", when_str="90d"))
    raw_macro.sort(key=lambda x: str(x.get("date") or ""), reverse=True)

    seen_toks = []
    for it in raw_macro:
        dt_iso = str(it.get("date") or "")[:10]
        if len(dt_iso) < 10 or dt_iso < cutoff_iso:
            continue
        title = str(it.get("title") or "").strip()
        summary = str(it.get("summary") or "").strip()
        if not _is_relevant_to_stock(title, summary, name, ysym) or _is_junk_or_roundup(title, summary):
            continue
        if not _is_macro_news(title, summary, ""):
            continue
        toks = _title_tokens(title)
        if not toks:
            continue
        if any(len(toks & prev) / max(1, len(toks | prev)) >= 0.50 for prev in seen_toks):
            continue
        seen_toks.append(toks)

        _, sc, rationale = _classify_and_score_news_rule(title, summary, hint_cat="Macro & Géopol.")
        if abs(sc) < 0.25:
            continue
        pros, cons = _extract_pros_cons_from_text(title, summary, "Macro & Géopol.", sc)
        low = f"{title} {summary}".lower()
        ev_type = "Macro & Stratégie"
        if any(k in low for k in ("tariff", "tarifs douaniers", "droits de douane", "trade war", "guerre commerciale", "sanction", "export ban", "export control", "geopolitic", "géopolitique", "china", "chine", "taiwan", "nato", "otan")):
            ev_type = "Géopolitique & Commerce"
        elif any(k in low for k in ("antitrust", "regulator", "régulateur", "réglementation", "regulation", "ai act", "dma ", "surtaxe", "tax")):
            ev_type = "Réglementation & Fiscalité"
        elif any(k in low for k in ("rate", "taux", "fed ", "ecb ", "bce ", "inflation", "recession", "récession", "macro", "oil", "gold", "copper", "uranium")):
            ev_type = "Macroéconomie & Taux"
        elif any(k in low for k in ("supply chain", "chaîne d'approvisionnement", "strategic", "stratégique", "market share", "competition", "concurrence", "datacenter", "grid")):
            ev_type = "Enjeu Stratégique"

        slug = re.sub(r"[^a-z0-9]", "", title.lower())[:28]
        items.append({
            "id": f"mac_{dt_iso}_{slug}",
            "item_type": "macro",
            "event_type": ev_type,
            "title": title,
            "summary": summary or f"{ev_type} impactant {name} ({it.get('source') or 'Presse'}).",
            "content": summary or f"Actualité {ev_type.lower()} concernant {name} relayée le {dt_iso} par {it.get('source') or 'la presse'} : « {title} ».",
            "highlights": [],
            "pros": pros,
            "cons": cons,
            "impact_rationale": rationale,
            "source": it.get("source") or "Macro / Presse",
            "url": it.get("url") or "",
            "date": dt_iso,
            "category": "Macro & Géopol.",
            "score": sc,
            "sources_count": 1,
            "ai_scored": False,
        })
        if len(items) >= max_items:
            break
    return items


def _classify_and_score_news_rule(title, summary="", hint_cat=None, hint_score=None):
    """Moteur autonome bilingue FR/EN : classe la catégorie, attribue une note d'impact (-10 à +10) et explique la note."""
    txt = f"{title or ''} {summary or ''}".lower()
    cat = hint_cat
    if not cat:
        cat = "Marché & Secteur"
        for cname, kws in NEWS_CAT_RULES:
            if any(kw in txt for kw in kws):
                cat = cname
                break

    matched_pos = []
    matched_neg = []
    if hint_score is not None:
        score = float(hint_score)
        rationale = f"Barème officiel dépôt réglementaire ({cat}) : {'+' if score >= 0 else ''}{score:.2f}"
    else:
        pos_s = 0.0
        neg_s = 0.0
        for pts, kws in NEWS_POS_PATTERNS:
            hits = [kw for kw in kws if kw in txt]
            if hits:
                pos_s = max(pos_s, pts) + min(1.5, (len(hits) - 1) * 0.6)
                matched_pos.extend(hits[:2])
        for pts, kws in NEWS_NEG_PATTERNS:
            hits = [kw for kw in kws if kw in txt]
            if hits:
                neg_s = min(neg_s, pts) - min(1.5, (len(hits) - 1) * 0.6)
                matched_neg.extend(hits[:2])
        # Patterns regex complémentaires (ex: "BMO cuts Adyen stock rating")
        if re.search(r"cuts?\s+[a-z0-9&'.-]+(?:\s+stock)?\s+rating", txt):
            neg_s = min(neg_s, -3.0)
            matched_neg.append("rating cut")
            cat = "Recommandations"
        elif re.search(r"(?:raises?|hikes?|boosts?)\s+[a-z0-9&'.-]+(?:\s+stock)?\s+rating", txt):
            pos_s = max(pos_s, 3.0)
            matched_pos.append("rating raised")
            cat = "Recommandations"
        if any(k in txt for k in ("prioritises investment", "prioritizes investment", "ramps up investment", "heavy investment", "accélère ses investissements")):
            # Cycle d'investissement : positif long terme (+0.8) ou légère vigilance marges court terme (-0.6 si "margin" ou "cost" cité)
            if any(w in txt for w in ("margin", "cost", "profit", "uncertainty", "marge", "coût")):
                neg_s = min(neg_s, -0.8)
                matched_neg.append("investissements / pression marges CT")
            elif pos_s == 0 and neg_s == 0:
                pos_s = 0.6
                matched_pos.append("investissements croissance")
        raw = pos_s + neg_s
        mult = 1.0
        if cat in ("Résultats & Guidance", "Contrats & Carnet", "FDA / Réglem."):
            mult = 1.15
        elif cat == "Macro & Géopol.":
            mult = 1.10
        elif cat == "Communication":
            mult = 1.05
        elif cat == "Marché & Secteur":
            mult = 0.72
        elif cat == "Recommandations":
            mult = 0.85
            if abs(raw) < 0.20:
                if any(w in txt for w in ("buy", "achat", "outperform", "overweight", "surperformance")):
                    raw = 0.50
                    matched_pos.append("opinion positive")
                elif any(w in txt for w in ("sell", "vendre", "underperform", "underweight")):
                    raw = -0.50
                    matched_neg.append("opinion négative")
        raw *= mult
        score = _snap_01(raw, -10.0, 10.0)

        r_parts = []
        if matched_pos:
            r_parts.append(f"Signaux positifs : {', '.join(dict.fromkeys(matched_pos))}")
        if matched_neg:
            r_parts.append(f"Signaux négatifs : {', '.join(dict.fromkeys(matched_neg))}")
        if not r_parts:
            r_parts.append("Information factuelle / suivi courant sans catalyseur directionnel fort (0.00)")
        if mult != 1.0 and abs(score) > 0:
            r_parts.append(f"Coeff. catégorie {cat} (×{mult:.2f})")
        rationale = " • ".join(r_parts)

    return cat, _snap_01(score, -10.0, 10.0), rationale


def _clean_news_title(title):
    t = re.sub(r"\s+", " ", str(title or "")).strip()
    if " - " in t:
        parts = t.rsplit(" - ", 1)
        if len(parts[1]) <= 45 and len(parts[0]) >= 18:
            return parts[0].strip(), parts[1].strip()
    return t, None


def _title_tokens(title):
    t = re.sub(r"[^a-z0-9àâäéèêëïîôöùûüç]+", " ", (title or "").lower())
    stop = {"the", "and", "for", "with", "from", "that", "this", "stock", "shares", "inc", "corp", "les", "des", "une", "pour", "dans", "sur", "par", "avec", "est", "sont", "action", "bourse"}
    return {w for w in t.split() if len(w) >= 3 and w not in stop}


def _fetch_google_news_rss(name, ysym, lang="fr", max_items=6, query_mode="general", when_str="90d"):
    items = []
    if not name:
        return items
    clean_name = re.sub(r"\s*\([^)]*\)", "", name).strip()
    base_sym = (ysym or "").split(".")[0].strip()
    sym_part = f' OR "{base_sym}"' if (base_sym and len(base_sym) >= 2 and not base_sym.isdigit()) else ""
    when_q = f" when:{when_str}" if when_str else ""

    if query_mode == "analyst":
        if lang == "fr":
            q = f'"{clean_name}" ("objectif de cours" OR recommandation OR analyste OR surpondérer OR "relève son objectif" OR "abaisse son objectif" OR "à l\'achat"){when_q}'
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=fr&gl=FR&ceid=FR:fr"
        else:
            q = f'("{clean_name}"{sym_part}) ("price target" OR upgrade OR downgrade OR "initiates coverage" OR "maintains buy" OR "raises target" OR "lowers target"){when_q}'
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=en-US&gl=US&ceid=US:en"
    elif query_mode == "earnings":
        if lang == "fr":
            q = f'"{clean_name}" ("résultats trimestriels" OR "résultats annuels" OR "chiffre d\'affaires" OR "conférence résultats" OR transcript){when_q}'
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=fr&gl=FR&ceid=FR:fr"
        else:
            q = f'("{clean_name}"{sym_part}) ("earnings call transcript" OR "earnings call" OR "quarterly results" OR "Q1" OR "Q2" OR "Q3" OR "Q4"){when_q}'
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=en-US&gl=US&ceid=US:en"
    elif query_mode == "communication":
        if lang == "fr":
            q = f'"{clean_name}" ("Investor Day" OR "Capital Markets Day" OR "Journée Investisseurs" OR "conférence investisseurs" OR "plan stratégique" OR keynote){when_q}'
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=fr&gl=FR&ceid=FR:fr"
        else:
            q = f'("{clean_name}"{sym_part}) ("Investor Day" OR "Capital Markets Day" OR "fireside chat" OR "keynote" OR "conference transcript" OR "investor presentation"){when_q}'
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=en-US&gl=US&ceid=US:en"
    elif query_mode == "macro":
        if lang == "fr":
            q = f'"{clean_name}" (géopolitique OR "tarifs douaniers" OR "droits de douane" OR sanctions OR réglementation OR macro OR taux OR stratégique OR "chaîne d\'approvisionnement" OR concurrence){when_q}'
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=fr&gl=FR&ceid=FR:fr"
        else:
            q = f'("{clean_name}"{sym_part}) (tariff OR geopolitical OR sanctions OR "export control" OR regulation OR antitrust OR macro OR "interest rates" OR "supply chain" OR strategic){when_q}'
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=en-US&gl=US&ceid=US:en"
    else:
        if lang == "fr":
            q = f'"{clean_name}" (bourse OR action OR résultats OR contrat OR investing){when_q}'
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=fr&gl=FR&ceid=FR:fr"
        else:
            q = f'("{clean_name}"{sym_part}) (stock OR earnings OR contract OR guidance OR investing){when_q}'
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=en-US&gl=US&ceid=US:en"
    try:
        xml_txt = http_get_text(url, timeout=6)
        root = ET.fromstring(xml_txt)
        for it in root.findall(".//item")[:max_items * 2]:
            raw_t = (it.findtext("title") or "").strip()
            link = (it.findtext("link") or "").strip()
            pub_raw = (it.findtext("pubDate") or "").strip()
            desc_raw = (it.findtext("description") or "").strip()
            desc_clean = re.sub(r"<[^>]+>", " ", desc_raw)
            desc_clean = re.sub(r"\s+", " ", desc_clean).strip()
            src_el = it.find("source")
            src_name = (src_el.text or "").strip() if src_el is not None else ""
            title, suf_src = _clean_news_title(raw_t)
            source = src_name or suf_src or "Google News"
            if not title or len(title) < 12:
                continue
            if desc_clean.lower().startswith(title[:28].lower()):
                desc_clean = ""
            if len(desc_clean) > 340:
                desc_clean = desc_clean[:337].rsplit(" ", 1)[0] + "…"
            try:
                dt_obj = parsedate_to_datetime(pub_raw)
                dt_iso = dt_obj.astimezone(timezone.utc).strftime("%Y-%m-%d")
            except Exception:
                dt_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            items.append({
                "title": title,
                "summary": desc_clean,
                "source": source,
                "url": link,
                "date": dt_iso,
                "lang": lang,
                "hint_cat": "Recommandations" if query_mode == "analyst" else ("Communication" if query_mode == "communication" else ("Macro & Géopol." if query_mode == "macro" else None)),
            })
            if len(items) >= max_items:
                break
    except Exception:
        pass
    return items


def _fetch_yahoo_news(tk, max_items=6):
    items = []
    if tk is None:
        return items
    try:
        raw_list = tk.news or []
        for entry in raw_list[:max_items]:
            if not isinstance(entry, dict):
                continue
            content = entry.get("content") if isinstance(entry.get("content"), dict) else entry
            title = str(content.get("title") or "").strip()
            if not title:
                continue
            summary = str(content.get("summary") or content.get("description") or "").strip()
            if len(summary) > 420:
                summary = summary[:417].rsplit(" ", 1)[0] + "…"
            prov = content.get("provider")
            source = (prov.get("displayName") if isinstance(prov, dict) else None) or content.get("publisher") or "Yahoo Finance"
            canon = content.get("canonicalUrl")
            click = content.get("clickThroughUrl")
            url = (canon.get("url") if isinstance(canon, dict) else None) or (click.get("url") if isinstance(click, dict) else None) or content.get("link") or ""
            pub_date = content.get("pubDate") or content.get("providerPublishTime")
            if isinstance(pub_date, (int, float)) and pub_date > 0:
                dt_iso = datetime.fromtimestamp(float(pub_date), tz=timezone.utc).strftime("%Y-%m-%d")
            elif isinstance(pub_date, str) and len(pub_date) >= 10:
                dt_iso = pub_date[:10]
            else:
                dt_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            items.append({
                "title": title,
                "summary": summary,
                "source": str(source).strip() or "Yahoo Finance",
                "url": str(url).strip(),
                "date": dt_iso,
                "lang": "en",
            })
    except Exception:
        pass
    return items


def _fetch_finnhub_news(ysym, max_items=5):
    api_key = os.environ.get("FINNHUB_API_KEY", "").strip()
    if not api_key or not ysym or "." in ysym or _API_QUOTA["finnhub"] >= 55:
        return []
    items = []
    try:
        _API_QUOTA["finnhub"] += 1
        now_d = datetime.now(timezone.utc)
        from_d = (now_d - pd.Timedelta(days=90)).strftime("%Y-%m-%d")
        to_d = now_d.strftime("%Y-%m-%d")
        url = f"https://finnhub.io/api/v1/company-news?symbol={urllib.parse.quote(ysym)}&from={from_d}&to={to_d}&token={urllib.parse.quote(api_key)}"
        rows = _http_get_json_custom(url, timeout=7)
        if not isinstance(rows, list):
            return []
        for r in rows[:max_items]:
            t = str(r.get("headline") or "").strip()
            if not t:
                continue
            sm = str(r.get("summary") or "").strip()
            if len(sm) > 420:
                sm = sm[:417].rsplit(" ", 1)[0] + "…"
            ts = safe_float(r.get("datetime"))
            dt_iso = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d") if ts else to_d
            items.append({
                "title": t,
                "summary": sm,
                "source": str(r.get("source") or "Finnhub").strip(),
                "url": str(r.get("url") or "").strip(),
                "date": dt_iso,
                "lang": "en",
            })
    except Exception:
        pass
    return items


def _fetch_sec_8k_events(ysym, max_items=4):
    """Récupère les événements matériels officiels SEC 8-K récents (< 180 jours) pour les titres US."""
    if not ysym or "." in ysym:
        return []
    cik_map = _load_sec_cik_map()
    up = ysym.strip().upper()
    cik = cik_map.get(up) or cik_map.get(up.replace("-", "."))
    if not cik:
        return []
    items = []
    try:
        time.sleep(0.10)
        sub = _http_get_json_custom(f"https://data.sec.gov/submissions/CIK{cik}.json", headers=SEC_HEADERS, timeout=10)
        rec = ((sub or {}).get("filings") or {}).get("recent") or {}
        forms = rec.get("form") or []
        dates = rec.get("filingDate") or []
        acc_nos = rec.get("accessionNumber") or []
        docs = rec.get("primaryDocument") or []
        item_codes_list = rec.get("items") or []
        cutoff = (datetime.now(timezone.utc) - pd.Timedelta(days=180)).strftime("%Y-%m-%d")
        cik_int = str(int(cik))
        for i in range(min(len(forms), len(dates), 45)):
            if forms[i] not in ("8-K", "8-K/A"):
                continue
            f_date = str(dates[i] or "")
            if f_date < cutoff:
                break
            raw_codes = item_codes_list[i] if i < len(item_codes_list) else []
            if isinstance(raw_codes, str):
                raw_codes = [c.strip() for c in raw_codes.split(",") if c.strip()]
            chosen = None
            for code in raw_codes:
                if code in SEC_8K_ITEM_META:
                    chosen = SEC_8K_ITEM_META[code]
                    break
            if not chosen:
                continue
            acc_clean = str(acc_nos[i] or "").replace("-", "")
            doc_name = str(docs[i] or "")
            sec_url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_clean}/{doc_name}" if (acc_clean and doc_name) else f"https://www.sec.gov/edgar/browse/?CIK={cik}"
            items.append({
                "title": chosen[0],
                "summary": f"Dépôt réglementaire officiel SEC Form {forms[i]} (Item {', '.join(raw_codes[:3])}).",
                "source": "SEC 8-K",
                "url": sec_url,
                "date": f_date,
                "lang": "fr",
                "hint_cat": chosen[1],
                "hint_score": chosen[2],
            })
            if len(items) >= max_items:
                break
    except Exception:
        pass
    return items


def _enrich_news_with_gemini_flash(name, items):
    """Hook optionnel (GEMINI_API_KEY) : génère résumé FR + points positifs/négatifs + note d'impact moyenne (-10 à +10)."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or not items or _API_QUOTA["gemini"] >= 140:
        return items
    try:
        _API_QUOTA["gemini"] += 1
        subset = [it for it in items if it.get("item_type") not in ("recommendation", "earnings")][:12]
        if not subset:
            return items
        lines = [f"{i+1}. [{it['date']}] ({it['category']} / {it['source']}) {it['title']} — {it.get('summary','')[:160]}" for i, it in enumerate(subset)]
        prompt = (
            f"Tu es analyste actions senior. Pour '{name}', analyse l'impact fondamental de chaque actualité ou conférence sur la thèse "
            f"(note de -10.00 catastrophe à +10.00 catalyseur majeur, 0 = neutre, précision 0.10).\n"
            f"Réponds UNIQUEMENT en JSON strict : un tableau d'objets "
            f"[{{\"idx\":1,\"score\":3.5,\"cat\":\"Communication\",\"summary_fr\":\"Résumé court 1 phrase.\",\"content_fr\":\"Retranscription structurée en 2-3 phrases en français.\",\"pros\":[\"Point positif 1\",\"Point positif 2\"],\"cons\":[\"Point négatif ou vigilance\"],\"rationale\":\"Justification concise de la note.\"}}].\n"
            f"Catégories autorisées : Résultats & Guidance, Contrats & Carnet, FDA / Réglem., M&A & Stratégie, Macro & Géopol., Communication, Gouvernance, Recommandations, Marché & Secteur.\n\n"
            + "\n".join(lines)
        )
        body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
        }).encode("utf-8")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={urllib.parse.quote(api_key)}"
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=14) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        txt = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text") or ""
        parsed = json.loads(txt)
        if isinstance(parsed, list):
            for row in parsed:
                idx = int(row.get("idx", 0)) - 1
                if 0 <= idx < len(subset):
                    sc = safe_float(row.get("score"))
                    if sc is not None:
                        subset[idx]["score"] = _snap_01(sc, -10.0, 10.0)
                    cat = str(row.get("cat") or "").strip()
                    if cat in NEWS_CAT_WEIGHTS:
                        subset[idx]["category"] = "Recommandations" if cat == "Analystes" else cat
                    s_fr = str(row.get("summary_fr") or "").strip()
                    if s_fr:
                        subset[idx]["summary"] = s_fr
                    c_fr = str(row.get("content_fr") or "").strip()
                    if c_fr:
                        subset[idx]["content"] = c_fr
                    if isinstance(row.get("pros"), list) and row["pros"]:
                        subset[idx]["pros"] = [str(p).strip() for p in row["pros"][:3] if str(p).strip()]
                    if isinstance(row.get("cons"), list) and row["cons"]:
                        subset[idx]["cons"] = [str(c).strip() for c in row["cons"][:3] if str(c).strip()]
                    rat = str(row.get("rationale") or "").strip()
                    if rat:
                        subset[idx]["impact_rationale"] = rat
                    subset[idx]["ai_scored"] = True
    except Exception:
        pass
    return items


def fetch_stock_news_flow(mic_ticker, ysym, name, tk=None, currency="USD", price_now=None):
    """Centre de gestion des news v4.12 : Zéro 0,00 • Filtre pertinence strict • Catalyseurs stratégiques + Critiques + Recos + Résultats + Communication."""
    # 1. Sources presse récente (90 jours) & SEC 8-K
    media_raw = []
    media_raw.extend(_fetch_yahoo_news(tk, max_items=6))
    media_raw.extend(_fetch_google_news_rss(name, ysym, lang="fr", max_items=5, query_mode="general", when_str="90d"))
    media_raw.extend(_fetch_google_news_rss(name, ysym, lang="en", max_items=5, query_mode="general", when_str="90d"))
    media_raw.extend(_fetch_finnhub_news(ysym, max_items=4))
    sec_8k = _fetch_sec_8k_events(ysym, max_items=4)

    # 2. Recommandations analystes multi-sources (fenêtre stricte 90 jours / 3 mois, jusqu'à 12 notes)
    rec_items = _fetch_analyst_recommendations(tk, ysym, name, currency, price_now=price_now, max_items=12, days_window=90)

    # 3. Publications Earnings & Transcripts récents uniquement (année en cours + rapport annuel N-1/N)
    earn_items = _fetch_earnings_events(
        tk, mic_ticker, ysym, name, currency,
        price_now=price_now, sec_8k_items=sec_8k, media_items=media_raw, max_items=5
    )

    # 4. Communications, Conférences, Investor Days, Capital Markets Days, Keynotes
    comm_items = _fetch_communication_events(name, ysym, sec_8k_items=sec_8k, max_items=6)

    # 4b. Macro, Géopolitique & Enjeux Stratégiques affectant la société
    macro_items = _fetch_macro_events(name, ysym, max_items=6)

    # 5. Déduplication presse générale + SEC 8-K (hors 7.01 déjà intégré dans Communication)
    all_raw = media_raw + [s for s in sec_8k if s.get("hint_cat") != "Communication"]
    all_raw.sort(key=lambda x: str(x.get("date") or ""), reverse=True)
    deduped_media = []
    existing_special_toks = [_title_tokens(x["title"]) for x in (rec_items + earn_items + comm_items + macro_items)]
    for it in all_raw:
        if it.get("source") != "SEC 8-K":
            if not _is_relevant_to_stock(it.get("title", ""), it.get("summary", ""), name, ysym) or _is_junk_or_roundup(it.get("title", ""), it.get("summary", "")):
                continue
        toks = _title_tokens(it.get("title", ""))
        if not toks:
            continue
        it_date = str(it.get("date") or "")
        # Evite doublons avec les onglets déjà structurés (Recos / Earnings / Comm)
        if it.get("source") != "SEC 8-K" and any(len(toks & prev) / max(1, len(toks | prev)) >= 0.50 for prev in existing_special_toks if prev):
            continue
        dup_target = None
        for ex in deduped_media:
            if it.get("source") == "SEC 8-K" or ex.get("source") == "SEC 8-K":
                continue
            inter = len(toks & ex["_toks"])
            union = len(toks | ex["_toks"])
            if union and (inter / union) >= 0.50:
                dup_target = ex
                break
        if dup_target is not None:
            dup_target["sources_count"] = dup_target.get("sources_count", 1) + 1
            if (not dup_target.get("summary") and it.get("summary")) or ("investing" in str(it.get("source", "")).lower()):
                if it.get("summary"):
                    dup_target["summary"] = it["summary"]
                    dup_target["content"] = it["summary"]
                if "investing" in str(it.get("source", "")).lower():
                    dup_target["source"] = it["source"]
                    dup_target["url"] = it["url"]
            continue

        cat, score, rationale = _classify_and_score_news_rule(
            it.get("title", ""), it.get("summary", ""),
            hint_cat=it.get("hint_cat"), hint_score=it.get("hint_score")
        )
        # Politique stricte Zéro 0,00 : toute dépêche presse sans signal directionnel exploitable est écartée
        if it.get("source") != "SEC 8-K" and abs(score) < 0.25:
            continue
        slug = re.sub(r"[^a-z0-9]", "", (it.get("title", "").lower()))[:28]
        item_id = f"{it_date}_{slug}"
        summ = it.get("summary") or ""
        deduped_media.append({
            "id": item_id,
            "item_type": "sec_8k" if it.get("source") == "SEC 8-K" else ("recommendation" if cat == "Recommandations" else ("communication" if cat == "Communication" else "news")),
            "title": it["title"],
            "summary": summ,
            "content": summ or f"Dépêche {it.get('source') or 'Presse'} du {it_date} concernant {name} : « {it['title']} ».",
            "highlights": [],
            "pros": [],
            "cons": [],
            "impact_rationale": rationale,
            "source": it.get("source") or "Presse",
            "url": it.get("url") or "",
            "date": it_date,
            "category": cat,
            "score": score,
            "sources_count": 1,
            "ai_scored": False,
            "_toks": toks,
        })

    # Enrichissement IA Gemini Flash optionnel sur Macro + Communication + Presse + Transcripts
    enrich_pool = macro_items + comm_items + [e for e in earn_items if e.get("item_type") == "earnings_transcript"] + deduped_media[:10]
    _enrich_news_with_gemini_flash(name, enrich_pool)
    for it in deduped_media:
        it.pop("_toks", None)

    # Fusion ordonnée + tags is_catalyst / is_bad_news / is_macro / is_highlight + filtre ultime anti-0,00
    raw_combined = earn_items[:6] + rec_items[:12] + macro_items[:6] + comm_items[:6] + deduped_media[:12]
    combined = []
    for it in raw_combined:
        sc_f = _snap_01(float(it.get("score") or 0.0), -10.0, 10.0)
        if abs(sc_f) < 0.20:
            if it.get("item_type") == "earnings":
                sc_f = 0.20
            else:
                continue
        it["score"] = sc_f
        it["is_scheduled_earnings"] = _is_scheduled_earnings(it.get("title", ""), it.get("summary", ""), it.get("category", ""), it.get("item_type", ""))
        it["is_catalyst"] = _is_catalyst_news(it.get("title", ""), it.get("summary", ""), it.get("category", ""), sc_f, it.get("item_type", ""))
        it["is_bad_news"] = _is_bad_news(it.get("title", ""), it.get("summary", ""), it.get("category", ""), sc_f, it.get("item_type", ""))
        it["is_macro"] = _is_macro_news(it.get("title", ""), it.get("summary", ""), it.get("category", ""), it.get("item_type", ""))
        it["is_highlight"] = bool(
            abs(sc_f) >= 3.0
            or (it["is_catalyst"] and sc_f >= 2.5)
            or (it["is_bad_news"] and sc_f <= -2.0)
            or (it["is_macro"] and abs(sc_f) >= 2.0)
        )
        combined.append(it)
    combined.sort(key=lambda x: str(x.get("date") or ""), reverse=True)
    # Garantit au moins les 3 news les plus impactantes en "Marquantes" si le flux contient des news
    if combined and sum(1 for x in combined if x.get("is_highlight")) < min(3, len(combined)):
        for top_it in sorted(combined, key=lambda x: (abs(float(x["score"])), str(x.get("date") or "")), reverse=True)[:3]:
            top_it["is_highlight"] = True

    now_dt = datetime.now(timezone.utc)
    weighted_sum = 0.0
    weight_total = 0.0
    pos_c = neu_c = neg_c = 0
    rec_c = earn_c = comm_c = cat_c = bad_c = macro_c = hl_c = 0
    sources_used = []

    for it in combined:
        sc = float(it["score"])
        cat_w = NEWS_CAT_WEIGHTS.get(it["category"], 0.8)
        age_days = 15
        try:
            d_obj = datetime.strptime(it["date"][:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
            age_days = max(0, (now_dt - d_obj).days)
        except Exception:
            pass
        fresh_w = 1.0 if age_days <= 10 else 0.75 if age_days <= 30 else 0.50 if age_days <= 60 else 0.25 if age_days <= 120 else 0.15
        w = cat_w * fresh_w
        weighted_sum += sc * w
        weight_total += w
        if sc >= 1.5:
            pos_c += 1
        elif sc <= -1.5:
            neg_c += 1
        else:
            neu_c += 1
        if it["category"] == "Recommandations":
            rec_c += 1
        if it.get("item_type") in ("earnings", "earnings_transcript") or it["category"] == "Résultats & Guidance":
            earn_c += 1
        if it["category"] == "Communication":
            comm_c += 1
        if it.get("is_catalyst"):
            cat_c += 1
        if it.get("is_bad_news"):
            bad_c += 1
        if it.get("is_macro"):
            macro_c += 1
        if it.get("is_highlight"):
            hl_c += 1
        if it["source"] not in sources_used and len(sources_used) < 6:
            sources_used.append(it["source"])

    avg_score = round(weighted_sum / weight_total, 2) if weight_total > 0 else 0.0
    score_10 = round(max(0.0, min(10.0, 5.0 + avg_score / 2.0)), 1)
    top_cat = max(combined, key=lambda x: abs(x["score"])) if combined else None

    return {
        "avg_score": avg_score,
        "score_10": score_10,
        "counts": {"pos": pos_c, "neu": neu_c, "neg": neg_c, "rec": rec_c, "earnings": earn_c, "comm": comm_c, "catalysts": cat_c, "bad": bad_c, "macro": macro_c, "highlights": hl_c, "total": len(combined)},
        "sources": sources_used,
        "ai_mode": any(x.get("ai_scored") for x in combined),
        "top_catalyst": {"title": top_cat["title"], "score": top_cat["score"], "date": top_cat["date"], "category": top_cat["category"]} if top_cat else None,
        "items": combined,
    }


def _calc_sma_list(vals, period):
    n = len(vals)
    out = [None] * n
    if period <= 0 or n < period:
        return out
    csum = 0.0
    for i, v in enumerate(vals):
        csum += v
        if i >= period:
            csum -= vals[i - period]
        if i >= period - 1:
            out[i] = round(csum / period, 3)
    return out


def _calc_rsi_series(closes, period=14):
    n = len(closes)
    out = [None] * n
    if n <= period:
        return out
    gains = [0.0] * n
    losses = [0.0] * n
    for i in range(1, n):
        d = closes[i] - closes[i - 1]
        if d > 0:
            gains[i] = d
        else:
            losses[i] = -d
    avg_g = sum(gains[1:period + 1]) / period
    avg_l = sum(losses[1:period + 1]) / period
    out[period] = 100.0 if avg_l == 0 else round(100.0 - (100.0 / (1.0 + avg_g / avg_l)), 2)
    for i in range(period + 1, n):
        avg_g = (avg_g * (period - 1) + gains[i]) / period
        avg_l = (avg_l * (period - 1) + losses[i]) / period
        out[i] = 100.0 if avg_l == 0 else round(100.0 - (100.0 / (1.0 + avg_g / avg_l)), 2)
    return out


def _calc_stoch_rsi_series(rsi_vals, period=14, smooth_k=3):
    n = len(rsi_vals)
    raw = [None] * n
    for i in range(n):
        if rsi_vals[i] is None:
            continue
        window = [x for x in rsi_vals[max(0, i - period + 1):i + 1] if x is not None]
        if len(window) < max(5, period // 2):
            continue
        lo, hi = min(window), max(window)
        raw[i] = 50.0 if (hi - lo) < 1e-6 else ((rsi_vals[i] - lo) / (hi - lo)) * 100.0
    out = [None] * n
    for i in range(n):
        w = [x for x in raw[max(0, i - smooth_k + 1):i + 1] if x is not None]
        if w:
            out[i] = round(sum(w) / len(w), 1)
    return out


def compute_tech_chart_payload(hist_d, scale=1.0, max_bars=320):
    """
    PulseCap v4.13 — Série journalière OHLCV + MM20/MM50/MM100/MM200 + Bollinger + RSI(14) + StochRSI(14)
    + Tendances CT/MT/LT (Supports/Résistances) + Ratings Analyse Technique (6 jauges 1..10).
    """
    if hist_d is None or hist_d.empty or "Close" not in hist_d.columns:
        return None
    df = hist_d.copy()
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df = df[pd.to_numeric(df["Close"], errors="coerce").notna()]
    df = df[df["Close"] > 0]
    if len(df) < 25:
        return None

    # Garde jusqu'à 550 séances (~2,2 ans) pour chauffer MM200 avant de découper aux 320 dernières séances
    df = df.tail(550)
    dates = [d.strftime("%Y-%m-%d") for d in df.index]
    closes = [round(float(v) * scale, 3) for v in df["Close"].values]
    opens = [round(float(v) * scale, 3) if pd.notna(v) and v > 0 else closes[i] for i, v in enumerate(df["Open"].values)] if "Open" in df.columns else list(closes)
    highs = [round(float(v) * scale, 3) if pd.notna(v) and v > 0 else max(opens[i], closes[i]) for i, v in enumerate(df["High"].values)] if "High" in df.columns else list(closes)
    lows = [round(float(v) * scale, 3) if pd.notna(v) and v > 0 else min(opens[i], closes[i]) for i, v in enumerate(df["Low"].values)] if "Low" in df.columns else list(closes)
    vols = [int(max(0, float(v))) if pd.notna(v) else 0 for v in df["Volume"].values] if "Volume" in df.columns else [0] * len(closes)

    n = len(closes)
    mm20 = _calc_sma_list(closes, 20)
    mm50 = _calc_sma_list(closes, 50)
    mm100 = _calc_sma_list(closes, 100)
    mm200 = _calc_sma_list(closes, 200)
    rsi14 = _calc_rsi_series(closes, 14)
    stoch_rsi = _calc_stoch_rsi_series(rsi14, 14, 3)

    # Bandes de Bollinger (20, 2σ)
    bb_up = [None] * n
    bb_dn = [None] * n
    for i in range(19, n):
        win = closes[i - 19:i + 1]
        m = sum(win) / 20.0
        var = sum((x - m) ** 2 for x in win) / 20.0
        sd = math.sqrt(max(0.0, var))
        bb_up[i] = round(m + 2.0 * sd, 3)
        bb_dn[i] = round(max(0.001, m - 2.0 * sd), 3)

    p_now = closes[-1]

    def _horizon_sr(win_bars):
        sl_h = highs[-min(n, win_bars):]
        sl_l = lows[-min(n, win_bars):]
        # Cherche pivots locaux au-dessus (résistance) et en dessous (support)
        res_cands = []
        sup_cands = []
        ln = len(sl_h)
        for j in range(1, ln - 1):
            if sl_h[j] >= sl_h[j - 1] and sl_h[j] >= sl_h[j + 1] and sl_h[j] >= p_now * 1.005:
                res_cands.append(sl_h[j])
            if sl_l[j] <= sl_l[j - 1] and sl_l[j] <= sl_l[j + 1] and sl_l[j] <= p_now * 0.995:
                sup_cands.append(sl_l[j])
        res = max(sl_h) if not res_cands else (min(res_cands) if win_bars <= 30 else max(res_cands))
        if res < p_now:
            res = max(sl_h)
        sup = min(sl_l) if not sup_cands else (max(sup_cands) if win_bars <= 30 else min(sup_cands))
        if sup > p_now:
            sup = min(sl_l)
        dist_r = round(((p_now - res) / res) * 100.0, 2) if res > 0 else 0.0
        dist_s = round(((p_now - sup) / sup) * 100.0, 2) if sup > 0 else 0.0
        return round(res, 2), round(sup, 2), dist_r, dist_s

    def _trend_label(ma_fast, ma_slow, lookback=10):
        mf = ma_fast[-1]
        ms = ma_slow[-1]
        mf_prev = ma_fast[-min(n, lookback + 1)] if n > lookback else None
        pts = 0
        if mf is not None:
            pts += 1 if p_now > mf * 1.005 else (-1 if p_now < mf * 0.995 else 0)
            if mf_prev is not None:
                pts += 1 if mf > mf_prev * 1.003 else (-1 if mf < mf_prev * 0.997 else 0)
        if ms is not None:
            pts += 1 if p_now > ms * 1.005 else (-1 if p_now < ms * 0.995 else 0)
            if mf is not None:
                pts += 1 if mf > ms else -1
        if pts >= 2:
            return "Haussière"
        if pts <= -2:
            return "Baissière"
        return "Neutre"

    ct_r, ct_s, ct_dr, ct_ds = _horizon_sr(25)
    mt_r, mt_s, mt_dr, mt_ds = _horizon_sr(75)
    lt_r, lt_s, lt_dr, lt_ds = _horizon_sr(220)

    ct_tr = _trend_label(mm20, mm50, 5)
    mt_tr = _trend_label(mm50, mm100, 10)
    lt_tr = _trend_label(mm100, mm200, 20)

    def _clamp10(v):
        return max(1, min(10, int(round(v))))

    def _timing_score(tr, dist_r, dist_s, ref_ma):
        base = 7.2 if tr == "Haussière" else (5.0 if tr == "Neutre" else 3.2)
        if ref_ma and ref_ma > 0:
            diff_pct = ((p_now - ref_ma) / ref_ma) * 100.0
            base += max(-1.5, min(1.5, diff_pct / 8.0))
        # Bonus proximité support / potentiel vers résistance
        if dist_s <= 4.0 and abs(dist_r) >= 8.0:
            base += 1.2
        elif abs(dist_r) <= 2.5:
            base -= 0.8
        return _clamp10(base)

    rsi_now = rsi14[-1] if rsi14[-1] is not None else 50.0
    # Score RSI (1..10 : zone saine/opportunité 30-55 ou momentum contrôlé 55-68 bien noté, extrêmes pénalisés)
    if rsi_now <= 30:
        rsi_score = 9
    elif rsi_now <= 45:
        rsi_score = 8
    elif rsi_now <= 58:
        rsi_score = 7
    elif rsi_now <= 68:
        rsi_score = 5
    elif rsi_now <= 75:
        rsi_score = 3
    else:
        rsi_score = 2

    bb_pos = 50.0
    if bb_up[-1] is not None and bb_dn[-1] is not None and (bb_up[-1] - bb_dn[-1]) > 1e-6:
        bb_pos = round(((p_now - bb_dn[-1]) / (bb_up[-1] - bb_dn[-1])) * 100.0, 1)
    # Écart Bollinger (1..10 : proche bande basse = meilleur timing d'entrée)
    bb_score = _clamp10(9.5 - (max(0.0, min(100.0, bb_pos)) / 100.0) * 7.5)

    vol_avg20 = sum(vols[-20:]) / max(1, len(vols[-20:]))
    vol_avg5 = sum(vols[-5:]) / max(1, len(vols[-5:]))
    vol_ratio = round(vol_avg5 / vol_avg20, 2) if vol_avg20 > 0 else 1.0
    # Volumes anormaux (1..10)
    vol_score = _clamp10(min(10.0, max(1.0, vol_ratio * 4.5)))

    sl = slice(-max_bars, None)
    return {
        "dates": dates[sl],
        "o": opens[sl],
        "h": highs[sl],
        "l": lows[sl],
        "c": closes[sl],
        "v": vols[sl],
        "mm20": mm20[sl],
        "mm50": mm50[sl],
        "mm100": mm100[sl],
        "mm200": mm200[sl],
        "bb_up": bb_up[sl],
        "bb_dn": bb_dn[sl],
        "stoch_rsi": stoch_rsi[sl],
        "summary": {
            "ct": {"trend": ct_tr, "res": ct_r, "sup": ct_s, "dist_res": ct_dr, "dist_sup": ct_ds},
            "mt": {"trend": mt_tr, "res": mt_r, "sup": mt_s, "dist_res": mt_dr, "dist_sup": mt_ds},
            "lt": {"trend": lt_tr, "res": lt_r, "sup": lt_s, "dist_res": lt_dr, "dist_sup": lt_ds},
            "ratings": {
                "timing_ct": _timing_score(ct_tr, ct_dr, ct_ds, mm20[-1]),
                "timing_mt": _timing_score(mt_tr, mt_dr, mt_ds, mm50[-1]),
                "timing_lt": _timing_score(lt_tr, lt_dr, lt_ds, mm200[-1]),
                "rsi": rsi_score,
                "rsi_val": round(rsi_now, 1),
                "bollinger": bb_score,
                "bb_pos_pct": bb_pos,
                "vol_anormaux": vol_score,
                "vol_ratio": vol_ratio,
            },
            "mm200_now": mm200[-1],
            "mm50_now": mm50[-1],
            "mm20_now": mm20[-1],
            "stoch_rsi_now": stoch_rsi[-1],
        },
    }


# ============================================================================
# OMNIANALYST 3.0 — BENCHMARKS FORCE RELATIVE, CALENDRIER, PROVENANCE & RÉVISIONS
# ============================================================================
BENCHMARK_SYMBOLS = {
    "^GSPC": "S&P 500",
    "^STOXX": "STOXX 600",
    "^N225": "Nikkei 225",
    "^HSI": "Hang Seng",
    "SMH": "ETF Semi-conducteurs",
    "IGV": "ETF Logiciels/SaaS",
    "ITA": "ETF Défense & Aéro",
    "XLI": "ETF Industrie",
    "XLE": "ETF Énergie",
    "GDX": "ETF Mines & Or",
    "XLV": "ETF Santé",
    "XBI": "ETF Biotech",
    "XLF": "ETF Finance",
    "XLY": "ETF Conso Discr.",
    "XLP": "ETF Conso Défensive",
    "XLRE": "ETF Immobilier/Infra",
    "URA": "ETF Nucléaire/Uranium",
}


def fetch_benchmark_series():
    """Télécharge une seule fois par run (~15 mois journaliers) les indices & ETF sectoriels pour la Force Relative."""
    out = {}
    for sym in BENCHMARK_SYMBOLS:
        try:
            h = yf.Ticker(sym).history(period="15mo", interval="1d", auto_adjust=True)
            if h is not None and not h.empty and "Close" in h.columns:
                s = pd.to_numeric(h["Close"], errors="coerce").dropna()
                s = s[s > 0]
                if s.index.tz is not None:
                    s.index = s.index.tz_localize(None)
                s = s[~s.index.duplicated(keep="last")].sort_index()
                if len(s) >= 40:
                    out[sym] = s
        except Exception:
            pass
        time.sleep(0.12)
    return out


def _pick_market_and_sector_benchmarks(mic_ticker, info):
    mic = (mic_ticker.split(":")[0] if ":" in mic_ticker else "").upper()
    if mic in ("XPAR", "XAMS", "XETR", "MTAA", "XMAD", "XBRU", "XCSE", "XATH", "XOSL", "XSTO", "XSWX", "XLON", "XHEL", "XLIS"):
        mkt = "^STOXX"
    elif mic == "XTKS":
        mkt = "^N225"
    elif mic in ("XHKG", "XSHG", "XSHE"):
        mkt = "^HSI"
    else:
        mkt = "^GSPC"

    sec_txt = f"{info.get('sector') or ''} {info.get('industry') or ''}".lower()
    if any(k in sec_txt for k in ("semiconductor", "chip", "photonic", "optical")):
        sec = "SMH"
    elif any(k in sec_txt for k in ("uranium", "nuclear")):
        sec = "URA"
    elif any(k in sec_txt for k in ("aerospace", "defense")):
        sec = "ITA"
    elif any(k in sec_txt for k in ("software", "internet", "cyber", "cloud", "information technology")):
        sec = "IGV"
    elif "biotech" in sec_txt:
        sec = "XBI"
    elif any(k in sec_txt for k in ("health", "pharma", "medical", "diagnostic")):
        sec = "XLV"
    elif any(k in sec_txt for k in ("gold", "silver", "copper", "mining", "metal")):
        sec = "GDX"
    elif any(k in sec_txt for k in ("oil", "gas", "energy")):
        sec = "XLE"
    elif any(k in sec_txt for k in ("bank", "insurance", "financial", "capital market", "credit")):
        sec = "XLF"
    elif any(k in sec_txt for k in ("consumer defensive", "staple", "food", "beverage", "grocery")):
        sec = "XLP"
    elif any(k in sec_txt for k in ("consumer cyclical", "luxury", "retail", "travel", "auto", "restaurant")):
        sec = "XLY"
    elif any(k in sec_txt for k in ("real estate", "reit", "utilities")):
        sec = "XLRE"
    else:
        sec = "XLI"
    return mkt, sec


def _period_return_pct(series, days_back):
    if series is None or len(series) < 20:
        return None
    end_dt = series.index[-1]
    start_target = end_dt - pd.Timedelta(days=days_back)
    sub = series[series.index >= start_target]
    if len(sub) < 10:
        return None
    v0 = float(sub.iloc[0])
    v1 = float(sub.iloc[-1])
    if v0 <= 0 or v1 <= 0:
        return None
    return round(((v1 / v0) - 1.0) * 100.0, 2)


def compute_relative_strength(raw_daily, mic_ticker, info, benchmarks):
    """Calcule la Force Relative (3M, 6M, 12M) vs Marché & ETF Sectoriel + Beta 1 an."""
    if raw_daily is None or len(raw_daily) < 40 or not benchmarks:
        return None
    mkt_sym, sec_sym = _pick_market_and_sector_benchmarks(mic_ticker, info or {})
    mkt_s = benchmarks.get(mkt_sym) or benchmarks.get("^GSPC")
    if mkt_s is None:
        mkt_sym = "^GSPC"
    sec_s = benchmarks.get(sec_sym)

    st_3m = _period_return_pct(raw_daily, 92)
    st_6m = _period_return_pct(raw_daily, 183)
    st_12m = _period_return_pct(raw_daily, 365)

    mk_3m = _period_return_pct(mkt_s, 92) if mkt_s is not None else None
    mk_6m = _period_return_pct(mkt_s, 183) if mkt_s is not None else None
    mk_12m = _period_return_pct(mkt_s, 365) if mkt_s is not None else None

    sc_3m = _period_return_pct(sec_s, 92) if sec_s is not None else None
    sc_6m = _period_return_pct(sec_s, 183) if sec_s is not None else None

    def _diff(a, b):
        return round(a - b, 2) if (a is not None and b is not None) else None

    beta_1y = None
    if mkt_s is not None:
        try:
            cutoff = raw_daily.index[-1] - pd.Timedelta(days=365)
            r_st = raw_daily[raw_daily.index >= cutoff].pct_change().dropna()
            r_mk = mkt_s[mkt_s.index >= cutoff].pct_change().dropna()
            joined = pd.concat([r_st.rename("st"), r_mk.rename("mk")], axis=1).dropna()
            if len(joined) >= 60:
                var_mk = float(joined["mk"].var())
                if var_mk > 1e-10:
                    b_val = float(joined["st"].cov(joined["mk"]) / var_mk)
                    if -2.0 <= b_val <= 5.0:
                        beta_1y = round(b_val, 2)
        except Exception:
            pass
    if beta_1y is None:
        b_info = safe_float((info or {}).get("beta"))
        if b_info is not None and -2.0 <= b_info <= 5.0:
            beta_1y = round(b_info, 2)

    return {
        "benchmark_mkt": mkt_sym,
        "benchmark_mkt_label": BENCHMARK_SYMBOLS.get(mkt_sym, mkt_sym),
        "benchmark_sec": sec_sym if sec_s is not None else None,
        "benchmark_sec_label": BENCHMARK_SYMBOLS.get(sec_sym, sec_sym) if sec_s is not None else None,
        "stock_3m": st_3m,
        "stock_6m": st_6m,
        "stock_12m": st_12m,
        "rs_3m_vs_mkt": _diff(st_3m, mk_3m),
        "rs_6m_vs_mkt": _diff(st_6m, mk_6m),
        "rs_12m_vs_mkt": _diff(st_12m, mk_12m),
        "rs_3m_vs_sec": _diff(st_3m, sc_3m),
        "rs_6m_vs_sec": _diff(st_6m, sc_6m),
        "beta_1y": beta_1y,
    }


def extract_next_earnings(tk, info):
    """Récupère la prochaine date de résultats (pour l'indice Timing /10 — risque événementiel)."""
    today = datetime.now(timezone.utc).date()
    cand_dates = []
    try:
        cal = tk.calendar
        if isinstance(cal, dict):
            ed = cal.get("Earnings Date")
            if isinstance(ed, (list, tuple)):
                for d in ed:
                    if hasattr(d, "date"):
                        cand_dates.append(d.date())
                    elif isinstance(d, datetime):
                        cand_dates.append(d.date())
                    elif hasattr(d, "year"):
                        cand_dates.append(d)
            elif hasattr(ed, "year"):
                cand_dates.append(ed.date() if hasattr(ed, "date") else ed)
    except Exception:
        pass
    try:
        ts = (info or {}).get("earningsTimestamp") or (info or {}).get("earningsTimestampStart")
        if ts and float(ts) > 1e8:
            cand_dates.append(datetime.fromtimestamp(float(ts), tz=timezone.utc).date())
    except Exception:
        pass
    future = sorted(d for d in cand_dates if d >= today)
    if not future:
        return None
    nxt = future[0]
    days = (nxt - today).days
    return {"date": nxt.isoformat(), "days_until": int(days)}


def compute_history_revisions(hist_list, cur_eps1, cur_target):
    """Calcule gratuitement les révisions du consensus à 30j et 90j depuis score_history.json."""
    if not hist_list or not isinstance(hist_list, list):
        return {"eps_rev_30d_pct": None, "eps_rev_90d_pct": None, "target_rev_30d_pct": None, "target_rev_90d_pct": None}
    today = datetime.now(timezone.utc).date()

    def _find_near(days_ago):
        best = None
        best_gap = 999
        for row in hist_list:
            ds = row.get("date")
            if not ds:
                continue
            try:
                d = datetime.fromisoformat(ds[:10]).date()
                age = (today - d).days
                if age < int(days_ago * 0.55) or age > int(days_ago * 1.65):
                    continue
                gap = abs(age - days_ago)
                if gap < best_gap:
                    best_gap = gap
                    best = row
            except Exception:
                continue
        return best

    def _pct(cur, old):
        if cur is None or old is None or old <= 0:
            return None
        return round(((cur - old) / old) * 100.0, 2)

    r30 = _find_near(30)
    r90 = _find_near(90)
    return {
        "eps_rev_30d_pct": _pct(cur_eps1, r30.get("eps_n1") if r30 else None),
        "eps_rev_90d_pct": _pct(cur_eps1, r90.get("eps_n1") if r90 else None),
        "target_rev_30d_pct": _pct(cur_target, r30.get("target") if r30 else None),
        "target_rev_90d_pct": _pct(cur_target, r90.get("target") if r90 else None),
    }


def build_data_provenance(quant, valuation, consensus_data, buybacks, trade_curr, now_iso, revisions=None):
    """Trace l'origine, la fraîcheur et le recoupement multi-sources pour l'Indice de Confiance /100."""
    q_srcs = list((quant or {}).get("sources") or [])
    bb_srcs = list((buybacks or {}).get("sources") or [])
    all_srcs = []
    for s in q_srcs + bb_srcs:
        if s and s not in all_srcs:
            all_srcs.append(s)
    if not all_srcs:
        all_srcs = ["Yahoo Finance"]
    has_official = any(k in " ".join(all_srcs).lower() for k in ("sec", "edgar", "fmp", "nasdaq", "edinet", "akshare"))
    q_yrs = list((quant or {}).get("years") or [])
    fin_curr = (quant or {}).get("fin_currency") or trade_curr
    return {
        "collected_at": now_iso,
        "sources": all_srcs,
        "has_official_filing": bool(has_official),
        "cross_checked": bool(len(all_srcs) >= 2 or has_official),
        "financials_period": q_yrs[-1] if q_yrs else None,
        "financials_years_count": len(q_yrs),
        "fin_currency": fin_curr,
        "trade_currency": trade_curr,
        "currency_converted": bool(str(fin_curr).upper() != str(trade_curr).upper()),
        "consensus_analysts": (consensus_data or {}).get("analyst_count"),
        "revisions": revisions or {},
    }


def update_score_history_file(stocks_out, existing_hist, now_utc):
    """Met à jour score_history.json (append-only, max 1 point/jour et 120 points/titre)."""
    today_str = now_utc.strftime("%Y-%m-%d")
    out = dict(existing_hist or {})
    for mic, st in stocks_out.items():
        if not isinstance(st, dict) or not st.get("price"):
            continue
        cd = st.get("consensus_data") or {}
        val = st.get("valuation") or {}
        eps_list = cd.get("eps") or []
        eps_n1 = eps_list[1] if len(eps_list) >= 2 else None
        entry = {
            "date": today_str,
            "price": st.get("price"),
            "target": cd.get("target_mean") or st.get("consensus"),
            "eps_n1": eps_n1,
            "pe": val.get("pe_current"),
            "pfcf": val.get("pfcf_current"),
        }
        arr = list(out.get(mic) or [])
        if arr and arr[-1].get("date") == today_str:
            arr[-1] = entry
        else:
            arr.append(entry)
        if len(arr) > 120:
            arr = arr[-120:]
        out[mic] = arr
    return out


def fetch_stock_data(mic_ticker, meta, fx_map=None, benchmarks=None, hist_list=None, existing_stock=None):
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

    valuation, buybacks, fair_value_data, yf_annual_records = compute_valuation_and_buybacks(
        tk, raw_clean if not raw_clean.empty else adj_clean, info, is_pence
    )
    consensus_data = fetch_consensus_estimates(tk, info, price, fair_value_data, is_pence)
    quant_meta = {}
    existing_quant = (existing_stock or {}).get("quant") if isinstance(existing_stock, dict) else None
    quant = build_deep_quant_payload(
        tk, ysym, info, yf_annual_records,
        raw_clean if not raw_clean.empty else adj_clean,
        consensus_data, existing_quant=existing_quant, is_pence=is_pence, out_merged=quant_meta
    )
    buybacks = enrich_buybacks_multi_source(
        mic_ticker, ysym, meta.get("name", ""), buybacks,
        tk=tk, info=info, yf_records=yf_annual_records,
        hist_close=raw_clean if not raw_clean.empty else adj_clean,
        is_pence=is_pence, quant_meta=quant_meta
    )
    dividends = compute_dividend_history(
        div_dict, raw_daily, price, info, div_sources, scale=scale, eps_ttm=(fair_value_data or {}).get("eps_ttm")
    )
    valuation = build_deep_valuation_payload(
        tk, ysym, info, quant_meta, valuation,
        raw_clean if not raw_clean.empty else adj_clean,
        raw_daily, splits_series, dividends, consensus_data, fair_value_data,
        fx_map=fx_map, trade_curr=meta.get("currency", "USD"), is_pence=is_pence
    )
    tech_chart = compute_tech_chart_payload(hist_d, scale=scale, max_bars=320) if is_daily_fetched else None
    news_flow = fetch_stock_news_flow(mic_ticker, ysym, meta.get("name", ""), tk=tk, currency=meta.get("currency", "USD"), price_now=price)

    website = str(info.get("website") or "").strip()
    domain = ""
    if website:
        domain = website.replace("https://", "").replace("http://", "").split("/")[0].replace("www.", "")

    country = str(info.get("country") or "").strip() or None
    now_iso = datetime.now(timezone.utc).isoformat()
    relative_strength = compute_relative_strength(raw_daily, mic_ticker, info, benchmarks)
    next_earnings = extract_next_earnings(tk, info)
    eps_n1_cur = (consensus_data.get("eps") or [None, None])[1] if isinstance(consensus_data, dict) and len(consensus_data.get("eps") or []) >= 2 else None
    revisions = compute_history_revisions(hist_list, eps_n1_cur, (consensus_data or {}).get("target_mean") or target)
    data_provenance = build_data_provenance(
        quant, valuation, consensus_data, buybacks,
        meta.get("currency", "USD"), now_iso, revisions=revisions
    )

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
        "tech_chart": tech_chart,
        "news_flow": news_flow,
        "relative_strength": relative_strength,
        "next_earnings": next_earnings,
        "data_provenance": data_provenance,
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

    existing_hist = {}
    if os.path.exists(SCORE_HISTORY_FILE):
        try:
            with open(SCORE_HISTORY_FILE, "r", encoding="utf-8") as f:
                existing_hist = json.load(f)
        except Exception:
            existing_hist = {}

    print("=== 1/3 Mise à jour des taux de change FX ===")
    fx = fetch_fx_rates(existing.get("fx"))
    print("FX:", fx)

    print("=== 2/3 Chargement des benchmarks Marché & Secteurs (Force Relative) ===")
    benchmarks = fetch_benchmark_series()
    print(f"Benchmarks chargés : {len(benchmarks)}/{len(BENCHMARK_SYMBOLS)}")

    print(f"=== 3/3 Mise à jour de {len(all_tickers)} valeurs ===")
    stocks_out = dict(existing.get("stocks", {}))
    success, failed = 0, 0

    for idx, (mic, meta) in enumerate(all_tickers.items(), start=1):
        if not meta.get("yahoo"):
            continue
        try:
            res = fetch_stock_data(mic, meta, fx_map=fx, benchmarks=benchmarks, hist_list=existing_hist.get(mic), existing_stock=existing.get("stocks", {}).get(mic))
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

    try:
        updated_hist = update_score_history_file(stocks_out, existing_hist, now_utc)
        with open(SCORE_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(updated_hist, f, ensure_ascii=False, separators=(",", ":"))
        print(f"Historique consensus & cours sauvegardé -> {SCORE_HISTORY_FILE}")
    except Exception as e:
        print(f"[WARN] Impossible d'écrire {SCORE_HISTORY_FILE}: {e}")

    print(f"\nTerminé ! {success} réussies, {failed} ignorées/erreurs -> {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
