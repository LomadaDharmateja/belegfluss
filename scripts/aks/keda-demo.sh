#!/usr/bin/env bash
# The KEDA demonstration (M8, ADR-0036), run by aks.yml. Inside an api pod, the app's own code puts 90
# messages on dev's queue for documents that are already processed (its workload identity may send).
# The worker skips such documents, so nothing in dev changes. What is measured is KEDA: the worker
# goes from 0 to at most 3 copies while there are messages, and back to 0 after 5 quiet minutes.
# Dev's Container Apps worker reads the same queue and may take some of the messages: two consumers
# during a migration are safe (ADR-0004), and App Insights shows which runtime took which.
set -euo pipefail
ns=belegfluss
send='
from sqlalchemy import select
from belegfluss.db import make_session_factory
from belegfluss.models import Document
from belegfluss.pipeline import DONE
from belegfluss.queue import DocumentQueue
from belegfluss.settings import Settings

settings = Settings()
engine, factory = make_session_factory(settings.database_url, settings.database_entra_auth)
with factory() as session:
    ids = session.scalars(select(Document.id).where(Document.status.in_(DONE)).limit(30)).all()
engine.dispose()
queue = DocumentQueue.from_settings(settings)
sent = 0
while ids and sent < 90:
    for document_id in ids[: 90 - sent]:
        queue.send(document_id)
        sent += 1
print(f"sent {sent} messages for {len(ids)} processed documents")
'

start=$(date +%s)
echo "== $(date -u +%T) sending"
kubectl exec deployment/api --namespace "$ns" -- python -c "$send"
peak=0
for _ in $(seq 1 60); do # every 10 s, at most 10 minutes
  t=$(($(date +%s) - start))
  replicas=$(kubectl get deployment worker --namespace "$ns" --output jsonpath='{.status.replicas}')
  ready=$(kubectl get deployment worker --namespace "$ns" --output jsonpath='{.status.readyReplicas}')
  active=$(kubectl get scaledobject worker --namespace "$ns" \
    --output jsonpath='{.status.conditions[?(@.type=="Active")].status}')
  echo "t=${t}s copies=${replicas:-0} ready=${ready:-0} keda-active=${active}"
  [ "${replicas:-0}" -gt "$peak" ] && peak=${replicas:-0}
  if [ "$t" -gt 60 ] && [ "${replicas:-0}" = "0" ]; then break; fi
  sleep 10
done
echo "peak copies: $peak, back to 0 after $(($(date +%s) - start)) s"
kubectl get events --namespace "$ns" --sort-by .lastTimestamp |
  grep -E "ScaledObject|KEDAScale|worker" | tail -15
[ "$peak" -gt 0 ] # KEDA must have woken the worker
