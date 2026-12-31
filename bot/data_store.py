"""SQLite store shared by the downloader and the backtester: data/kalshi.db"""
import os
import sqlite3

DB = os.path.join("data", "kalshi.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS markets(
  ticker TEXT PRIMARY KEY, series TEXT, open_ts INTEGER, close_ts INTEGER,
  strike REAL, strike_type TEXT, result TEXT, expiration_value REAL, source TEXT);
CREATE TABLE IF NOT EXISTS candles(
  ticker TEXT, end_ts INTEGER, yes_bid REAL, yes_ask REAL, last REAL, volume REAL,
  PRIMARY KEY(ticker, end_ts));
CREATE TABLE IF NOT EXISTS candles_done(ticker TEXT PRIMARY KEY, n INTEGER);
CREATE TABLE IF NOT EXISTS spot(product TEXT, ts INTEGER, close REAL, PRIMARY KEY(product, ts));
CREATE INDEX IF NOT EXISTS markets_series ON markets(series);
"""


def connect():
    os.makedirs("data", exist_ok=True)
    con = sqlite3.connect(DB, timeout=120)  # several downloader threads may write at once
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    return con
