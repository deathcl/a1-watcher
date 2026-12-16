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
    oci identity-domains users list --endpoint "$DOMAIN_URL" \
      --filter 'userName eq "dawwadb@gmail.com"' \
      --query 'data.resources[].{id:id,userName:userName,displayName:displayName,state:"lifecycle-state",emails:emails}'
    ;;
  mydevices)
    DOMAIN_URL="https://idcs-aff20ea1c1af48fd92ffaad69d80f734.identity.oraclecloud.com:443"
    oci identity-domains my-devices list --endpoint "$DOMAIN_URL" \
      --query 'data.resources[].{id:id,displayName:"display-name",deviceType:"device-type",lastSync:"last-sync-time"}'
    ;;
  iduserget)
    DOMAIN_URL="https://idcs-aff20ea1c1af48fd92ffaad69d80f734.identity.oraclecloud.com:443"
    oci identity-domains users get --user-id "a1217d9ea2234ba99bf9767c019e4e91" --endpoint "$DOMAIN_URL" > /tmp/u.json
    python3 -c 'import json; d=json.load(open("/tmp/u.json"))["data"]; print("claves:", ", ".join(sorted(d.keys()))); [print(k, "=", json.dumps(d[k])[:300]) for k in d if any(s in k.lower() for s in ("mfa","factor","device","auth"))]'
    ;;
  resetmfa)
    DOMAIN_URL="https://idcs-aff20ea1c1af48fd92ffaad69d80f734.identity.oraclecloud.com:443"
    USER_ID="a1217d9ea2234ba99bf9767c019e4e91"
    oci identity-domains authentication-factors-remover create \
      --endpoint "$DOMAIN_URL" \
      --schemas '["urn:ietf:params:scim:schemas:oracle:idcs:AuthenticationFactorsRemover"]' \
      --user "{\"value\":\"$USER_ID\"}"
    ;;
  mfasetting)
    DOMAIN_URL="https://idcs-aff20ea1c1af48fd92ffaad69d80f734.identity.oraclecloud.com:443"
    oci identity-domains authentication-factor-settings list --endpoint "$DOMAIN_URL" > /tmp/s.json
    python3 -c 'import json; d=json.load(open("/tmp/s.json"))["data"]["resources"][0]; [print(k, "=", json.dumps(d[k])[:200]) for k in sorted(d) if any(s in k.lower() for s in ("enforce","mfa","push","totp","notification"))]'
    ;;
  *)
    echo "tarea desconocida: $task"
    exit 2
    ;;
esac