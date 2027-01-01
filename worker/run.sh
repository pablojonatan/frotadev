#!/bin/bash
# Roda o trabalhador até terminar o card ou até a próxima 01:00 (Bahia) = 04:00 UTC.
now=$(date -u +%s); t=$(date -u -d "today 04:00" +%s); [ "$t" -le "$now" ] && t=$(date -u -d "tomorrow 04:00" +%s)
secs=$(( t - now ))
exec timeout -s TERM -k 30 "$secs" /usr/bin/python3 /opt/akdemo/work/card4/worker.py
