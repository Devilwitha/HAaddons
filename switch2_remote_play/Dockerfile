ARG BUILD_FROM
FROM ${BUILD_FROM}

# s6-overlay (/init im Basis-Image) leert sonst die Umgebung für CMD: SUPERVISOR_TOKEN und die
# eigenen ENV-Werte (System, Version) kämen im Programm nicht an.
ENV S6_KEEP_ENV=1

# Fertige Alpine-Pakete: aiohttp mit C-Beschleunigung (WebSocket-Weiterleitung der Einzelbilder und des Tons),
# kein Compiler und kein pip beim Installieren auf dem HA-Rechner. paho-mqtt 1.x reicht für ha_sensors.py.
RUN apk add --no-cache python3 py3-aiohttp py3-paho-mqtt

ARG BUILD_VERSION
ENV SWITCH2_VERSION=${BUILD_VERSION}

COPY run.sh /run.sh
COPY app /app
RUN chmod a+x /run.sh

CMD ["/run.sh"]
