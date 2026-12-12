# a1-capacity-watch

Vigila la capacidad de `VM.Standard.A1.Flex` (2 OCPU / 12 GB) en la region
`sa-santiago-1` de Oracle Cloud y lanza la instancia en cuanto Oracle informa
que hay hueco.

## Como funciona

1. Lista las instancias. Si `a1-agentes` ya existe, no hace nada (idempotente).
2. Pide el informe de capacidad: una consulta de solo lectura, gratuita.
3. Si alguna zona de fallo responde `AVAILABLE`, lanza la instancia ahi.
4. Si no hay hueco, termina sin crear nada.

Se ejecuta cada 5 minutos mediante GitHub Actions, independientemente de que el
PC este encendido.

## Secretos

| Nombre | Contenido |
|---|---|
| `OCI_PRIVATE_KEY` | Clave privada de la API de Oracle (PEM) |
| `OCI_USER` | OCID del usuario |
| `OCI_FINGERPRINT` | Huella de la clave |

## Variables

| Nombre | Contenido |
|---|---|
| `OCI_TENANCY` | OCID de la tenencia |
| `OCI_AD` | Dominio de disponibilidad |
| `OCI_SUBNET` | OCID de la subred |
| `OCI_SSH_PUBKEY` | Clave publica SSH |

## Aviso

GitHub desactiva los flujos programados en repositorios sin actividad durante
60 dias. Si el repositorio se queda inactivo, hay que reactivarlo desde la
pestana Actions.