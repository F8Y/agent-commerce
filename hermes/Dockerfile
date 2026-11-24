ARG HERMES_TAG=stable
FROM nousresearch/hermes-agent:${HERMES_TAG}

COPY telegram_notices.py /opt/hermes/merx_telegram_notices.py
RUN python /opt/hermes/merx_telegram_notices.py
