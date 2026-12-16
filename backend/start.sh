#!/bin/sh
# Startet den Downloader im Container. Vorher wird yt-dlp aktualisiert: YouTube ändert oft
# etwas, und mit einer alten Version scheitern dann die Downloads. Heißt auch: Klappen
# plötzlich keine Downloads mehr, hilft meistens "docker compose restart".

# Fehlt ein Ordner auf dem Server, legt Docker ihn selbst an, aber er gehört dann root.
for ordner in "$DOWNLOADER_DATA" "$DOWNLOADER_MUSIC_DIR"; do
    if [ ! -w "$ordner" ]; then
        echo "FEHLER: In $ordner darf der Container nicht schreiben (Benutzer $(id -u):$(id -g))."
        echo "Prüfe in der docker-compose.yml, welcher Ordner dort eingebunden ist und wem er gehört."
        exit 1
    fi
done

# In die Pakete des Images darf nur root schreiben, deshalb liegt yt-dlp im Datenordner.
# Eigener Ordner je Python-Version, falls das Image später eine neuere bekommt.
ziel="$DOWNLOADER_DATA/pakete/$(python -c 'import sys; print("%d.%d" % sys.version_info[:2])')"

# Erst daneben installieren und ausprobieren, dann tauschen. Bricht etwas ab, bleibt die
# bisherige Version heil. [default] bringt das passende yt-dlp-ejs mit.
rm -rf "$ziel.neu"
if pip install --quiet --no-cache-dir --disable-pip-version-check --retries 1 --timeout 15 \
        --target "$ziel.neu" "yt-dlp[default]" \
    && PYTHONPATH="$ziel.neu" python -c "import yt_dlp, yt_dlp_ejs"; then
    rm -rf "$ziel"
    mv "$ziel.neu" "$ziel"
else
    echo "yt-dlp konnte nicht aktualisiert werden, es geht mit der vorhandenen Version weiter."
    rm -rf "$ziel.neu"
fi

# Was in PYTHONPATH steht, hat Vorrang vor den Paketen im Image
if [ -d "$ziel" ]; then
    export PYTHONPATH="$ziel"
fi

# exec: uvicorn ersetzt dieses Skript und bekommt so das Signal, wenn Docker den Container stoppt.
# Nur EIN Prozess (kein --workers), siehe downloader_app/app.py.
# --proxy-headers: Falls später ein https-Proxy davor sitzt, glaubt uvicorn ihm, dass die Anfrage per https kam
exec python -m uvicorn downloader_app.app:app --host 0.0.0.0 --port 8095 \
    --proxy-headers --forwarded-allow-ips "*"
