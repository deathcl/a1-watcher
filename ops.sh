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
idusers)
    DOMAIN_URL="https://idcs-aff20ea1c1af48fd92ffaad69d80f734.identity.oraclecloud.com:443"
    oci identity-domains users list --endpoint "$DOMAIN_URL" --compartment-id "$OCI_TENANCY" \
      --filter 'userName eq "dawwadb@gmail.com"' \
      --query 'data.resources[].{id:id,userName:userName,displayName:displayName,state:"lifecycle-state",emails:emails}'
    ;;
  mydevices)
    DOMAIN_URL="https://idcs-aff20ea1c1af48fd92ffaad69d80f734.identity.oraclecloud.com:443"
    oci identity-domains my-devices list --endpoint "$DOMAIN_URL"
    ;;
  *)
    echo "tarea desconocida: $task"
    exit 2
    ;;
esac