#!/usr/bin/env bash
set -euo pipefail
task="${1:-}"
case "$task" in
  whoami)
    oci iam user get --user-id "$OCI_USER" --query 'data.{name:name,state:"lifecycle-state"}'
    ;;
  apikeys)
    oci iam user api-key list --user-id "$OCI_USER" --query 'data[].{fingerprint:fingerprint,created:"time-created"}'
    ;;
  domains)
    oci iam domain list --compartment-id "$OCI_TENANCY" --query 'data[].{name:displayName,url:url,type:type,state:"lifecycle-state",ocid:id}'
    ;;
  *)
    echo "tarea desconocida: $task"
    exit 2
    ;;
esac