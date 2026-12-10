# Stack Terraform para Oracle Always Free (micro x86)

Este stack crea una instancia `VM.Standard.E2.1.Micro` eligiendo la imagen por
sistema operativo, versión y shape. Terraform filtra las imágenes compatibles,
así que no depende del selector de la consola.

## Requisitos

- VCN existente (`vcn-gestion`) con subnet pública (`public subnet-vcn-gestion`).
- Clave SSH pública.
- Compartment raíz (tenancy) OCID.

## Crear el stack en Resource Manager

1. Comprimí el contenido de esta carpeta en un ZIP (los `.tf` en la raíz del ZIP).
2. En OCI: **Developer Services → Resource Manager → Stacks → Create stack**.
3. Elegí **My configuration** → subir el ZIP.
4. Nombre: `gestion-micro`.
5. Compartment: root.
6. Completar variables:
   - `compartment_ocid`: OCID del tenancy (Profile → Tenancy).
   - `ssh_public_key`: contenido de `~/.ssh/oracle_gestion.pub`.
   - `vcn_display_name`: `vcn-gestion`.
   - `subnet_display_name`: `public subnet-vcn-gestion`.
   - `shape`: `VM.Standard.E2.1.Micro`.
   - `image_os`: `Oracle Linux`.
   - `image_version`: `9`.
7. **Create**.
8. **Apply**.

## Si la imagen no aparece

Cambiar variables:

- Ubuntu 24.04: `image_os = "Canonical Ubuntu"`, `image_version = "24.04"`.
- Oracle Linux 8: `image_os = "Oracle Linux"`, `image_version = "8"`.

El filtro `shape = VM.Standard.E2.1.Micro` debería descartar imágenes ARM.

## Outputs

- `public_ip`
- `image_name`
- `image_id`

El filtro `shape = VM.Standard.E2.1.Micro` descarta imágenes ARM. Si la imagen
elegida no es la esperada, cambiá `image_os` / `image_version`.
