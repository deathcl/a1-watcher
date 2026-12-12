#!/usr/bin/env python3
"""
Vigia de capacidad para Oracle Cloud Ampere A1.

Consulta el informe de capacidad (gratis, sin crear nada) y lanza la instancia
en el instante en que Oracle informa AVAILABLE.

Diseno: este proceso NO depende de que GitHub lo dispare cada 5 minutos.
Arranca, y se queda vigilando por dentro durante horas. Asi un solo disparo
cada varias horas basta para cubrir el dia.

Idempotente: si la instancia ya existe, no crea nada.
"""

import os
import sys
import time

import oci

TENANCY = os.environ["OCI_TENANCY"]
AD = os.environ["OCI_AD"]
SUBNET = os.environ["OCI_SUBNET"]
SSH_PUBKEY = os.environ["OCI_SSH_PUBKEY"]

SHAPE = "VM.Standard.A1.Flex"
OCPUS = 2
MEMORY_GB = 12
BOOT_GB = 100
INSTANCE_NAME = "a1-agentes"
FAULT_DOMAINS = ("FAULT-DOMAIN-1", "FAULT-DOMAIN-2", "FAULT-DOMAIN-3")

POLL_SECONDS = int(os.environ.get("POLL_SECONDS", "180"))
MAX_MINUTES = int(os.environ.get("MAX_MINUTES", "300"))


def log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


def pedir_relevo(continuar):
    """Comunica al workflow si debe encadenar otra ejecucion."""
    destino = os.environ.get("GITHUB_OUTPUT")
    if destino:
        with open(destino, "a", encoding="utf-8") as fh:
            fh.write("continuar=%s\n" % ("si" if continuar else "no"))


def instancia_existente(compute):
    """Devuelve la instancia viva con nuestro nombre, o None."""
    instancias = compute.list_instances(compartment_id=TENANCY).data
    for i in instancias:
        if i.display_name == INSTANCE_NAME and i.lifecycle_state not in (
            "TERMINATED",
            "TERMINATING",
        ):
            return i
    return None


def buscar_imagen(compute):
    imagenes = compute.list_images(
        compartment_id=TENANCY,
        operating_system="Canonical Ubuntu",
        operating_system_version="24.04",
        shape=SHAPE,
    ).data
    if not imagenes:
        return None
    return sorted(imagenes, key=lambda i: i.time_created)[-1]


def consultar_capacidad(compute):
    detalle = oci.core.models.CreateComputeCapacityReportDetails(
        compartment_id=TENANCY,
        availability_domain=AD,
        shape_availabilities=[
            oci.core.models.CreateCapacityReportShapeAvailabilityDetails(
                instance_shape=SHAPE,
                fault_domain=fd,
                instance_shape_config=oci.core.models.CapacityReportInstanceShapeConfig(
                    ocpus=OCPUS, memory_in_gbs=MEMORY_GB
                ),
            )
            for fd in FAULT_DOMAINS
        ],
    )
    return compute.create_compute_capacity_report(detalle).data


def lanzar(compute, imagen, fault_domain):
    detalle = oci.core.models.LaunchInstanceDetails(
        compartment_id=TENANCY,
        availability_domain=AD,
        fault_domain=fault_domain,
        shape=SHAPE,
        shape_config=oci.core.models.LaunchInstanceShapeConfigDetails(
            ocpus=OCPUS, memory_in_gbs=MEMORY_GB
        ),
        display_name=INSTANCE_NAME,
        source_details=oci.core.models.InstanceSourceViaImageDetails(
            image_id=imagen.id,
            boot_volume_size_in_gbs=BOOT_GB,
        ),
        create_vnic_details=oci.core.models.CreateVnicDetails(
            subnet_id=SUBNET,
            assign_public_ip=True,
        ),
        metadata={"ssh_authorized_keys": SSH_PUBKEY},
    )
    return compute.launch_instance(detalle).data


def main():
    cfg = oci.config.from_file()
    compute = oci.core.ComputeClient(cfg)

    # 1) Ya existe -> nada que hacer.
    try:
        ya = instancia_existente(compute)
    except oci.exceptions.ServiceError as exc:
        log("ERROR listando instancias: %s" % exc.message)
        pedir_relevo(True)
        return 1

    if ya:
        log("YA EXISTE: %s estado=%s. No se crea nada." % (ya.id, ya.lifecycle_state))
        pedir_relevo(False)
        return 0

    # 2) Imagen.
    try:
        imagen = buscar_imagen(compute)
    except oci.exceptions.ServiceError as exc:
        log("ERROR buscando imagen: %s" % exc.message)
        pedir_relevo(True)
        return 1

    if not imagen:
        log("ERROR: no hay imagen Ubuntu 24.04 para %s" % SHAPE)
        pedir_relevo(True)
        return 1

    log("Imagen: %s" % imagen.display_name)
    log("Vigilando %d minutos, consultando cada %d s." % (MAX_MINUTES, POLL_SECONDS))

    limite = time.time() + MAX_MINUTES * 60
    intento = 0

    while time.time() < limite:
        intento += 1
        try:
            informe = consultar_capacidad(compute)
        except oci.exceptions.ServiceError as exc:
            log("Intento %d: ERROR consultando capacidad: %s" % (intento, exc.message))
            time.sleep(POLL_SECONDS)
            continue

        libres = [
            s for s in informe.shape_availabilities
            if s.availability_status == "AVAILABLE"
        ]

        if not libres:
            estados = ",".join(
                "%s=%s" % (s.fault_domain, s.availability_status)
                for s in informe.shape_availabilities
            )
            log("Intento %d: sin hueco (%s)" % (intento, estados))
            time.sleep(POLL_SECONDS)
            continue

        fd = libres[0].fault_domain
        log("Intento %d: HUECO en %s -> lanzo ahora" % (intento, fd))

        try:
            creada = lanzar(compute, imagen, fd)
        except oci.exceptions.ServiceError as exc:
            if exc.status == 500 and "capacity" in (exc.message or "").lower():
                log("Oracle rechazo por capacidad: %s" % exc.message)
                time.sleep(POLL_SECONDS)
                continue
            log("ERROR lanzando: %s" % exc.message)
            pedir_relevo(True)
            return 1

        log("INSTANCIA CREADA: %s estado=%s" % (creada.id, creada.lifecycle_state))
        pedir_relevo(False)
        return 0

    log("Agotado el tiempo de vigilancia (%d min) sin hueco." % MAX_MINUTES)
    log("Pido relevo a la siguiente ejecucion.")
    pedir_relevo(True)
    return 0


if __name__ == "__main__":
    sys.exit(main())