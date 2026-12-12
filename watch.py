#!/usr/bin/env python3
"""
Vigia de capacidad para Oracle Cloud Ampere A1.

Consulta el informe de capacidad (gratis, sin crear nada) y lanza la instancia
en el instante en que Oracle informa AVAILABLE.

Idempotente: si la instancia ya existe, no hace nada.
"""

import os
import sys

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


def log(msg):
    print(msg, flush=True)


def main():
    cfg = oci.config.from_file()
    compute = oci.core.ComputeClient(cfg)

    # 1) Si ya existe, no crear otra.
    try:
        instancias = compute.list_instances(compartment_id=TENANCY).data
    except oci.exceptions.ServiceError as exc:
        log("ERROR listando instancias: %s" % exc.message)
        return 1

    vivas = [
        i for i in instancias
        if i.display_name == INSTANCE_NAME
        and i.lifecycle_state not in ("TERMINATED", "TERMINATING")
    ]
    if vivas:
        log("YA EXISTE: %s estado=%s" % (vivas[0].id, vivas[0].lifecycle_state))
        return 0

    # 2) Imagen Ubuntu 24.04 para ARM.
    try:
        imagenes = compute.list_images(
            compartment_id=TENANCY,
            operating_system="Canonical Ubuntu",
            operating_system_version="24.04",
            shape=SHAPE,
        ).data
    except oci.exceptions.ServiceError as exc:
        log("ERROR buscando imagen: %s" % exc.message)
        return 1

    if not imagenes:
        log("ERROR: no hay imagen Ubuntu 24.04 para %s" % SHAPE)
        return 1

    imagen = sorted(imagenes, key=lambda i: i.time_created)[-1]
    log("Imagen: %s" % imagen.display_name)

    # 3) Informe de capacidad (solo lectura).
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

    try:
        informe = compute.create_compute_capacity_report(detalle).data
    except oci.exceptions.ServiceError as exc:
        log("ERROR consultando capacidad: %s" % exc.message)
        return 1

    estados = ", ".join(
        "%s=%s" % (s.fault_domain, s.availability_status)
        for s in informe.shape_availabilities
    )
    log("Capacidad: %s" % estados)

    libres = [
        s for s in informe.shape_availabilities
        if s.availability_status == "AVAILABLE"
    ]
    if not libres:
        log("Sin hueco. No se crea nada.")
        return 0

    fd = libres[0].fault_domain
    log("HUECO DETECTADO en %s. Lanzando." % fd)

    # 4) Lanzamiento.
    lanzamiento = oci.core.models.LaunchInstanceDetails(
        compartment_id=TENANCY,
        availability_domain=AD,
        fault_domain=fd,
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

    try:
        respuesta = compute.launch_instance(lanzamiento)
    except oci.exceptions.ServiceError as exc:
        if exc.status == 500 and "capacity" in (exc.message or "").lower():
            log("Oracle rechazo el lanzamiento por capacidad: %s" % exc.message)
            return 0
        log("ERROR lanzando: %s" % exc.message)
        return 1

    log("INSTANCIA CREADA: %s estado=%s" % (
        respuesta.data.id, respuesta.data.lifecycle_state
    ))
    return 0


if __name__ == "__main__":
    sys.exit(main())