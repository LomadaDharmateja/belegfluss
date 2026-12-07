# n8n for Belegfluss (ADR-0030): headless, the workflows from git baked into the image.
# The image carries a ready SQLite database with the workflows imported and published, so a cold start
# does no imports and no database password exists. A workflow changes only through a pull request.
FROM n8nio/n8n:3.4.4@sha256:239af82b5092901ccf086942e1312a535faf6e329053ba653dad310eba119d19

# No editor, no run history (no invoice data stays in n8n), no telemetry to n8n.
# "none" only marks a finished run as deleted; the run (the whole email) and its attachment files are
# erased by a cleanup that by default waits 1 hour and runs every 15 minutes. Buffer 0 and every
# minute: gone within about a minute (test_n8n_keeps_no_copy_of_an_email). SQLite doesn't overwrite
# what it deletes, so traces stay in unused database pages until the replica stops (ADR-0030).
ENV N8N_DISABLE_UI=true \
    EXECUTIONS_DATA_SAVE_ON_SUCCESS=none \
    EXECUTIONS_DATA_SAVE_ON_ERROR=none \
    EXECUTIONS_DATA_SAVE_MANUAL_EXECUTIONS=false \
    EXECUTIONS_DATA_SAVE_ON_PROGRESS=false \
    EXECUTIONS_DATA_HARD_DELETE_BUFFER=0 \
    EXECUTIONS_DATA_PRUNE_HARD_DELETE_INTERVAL=1 \
    N8N_DIAGNOSTICS_ENABLED=false \
    N8N_VERSION_NOTIFICATIONS_ENABLED=false \
    N8N_TEMPLATES_ENABLED=false \
    N8N_PERSONALIZATION_ENABLED=false \
    N8N_HIRING_BANNER_ENABLED=false \
    N8N_LOG_LEVEL=warn \
    N8N_PAYLOAD_SIZE_MAX=32 \
    N8N_BLOCK_ENV_ACCESS_IN_NODE=false

COPY --chown=node:node workflows /opt/belegfluss/workflows
RUN n8n import:workflow --separate --input=/opt/belegfluss/workflows \
 && for file in /opt/belegfluss/workflows/*.json; do \
      n8n publish:workflow --id="$(node -e "process.stdout.write(require('$file').id)")" || exit 1; \
    done
