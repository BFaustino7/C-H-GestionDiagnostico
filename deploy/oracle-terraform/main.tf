terraform {
  required_version = ">= 1.5.0"

  required_providers {
    oci = {
      source  = "oracle/oci"
      version = ">= 6.0.0"
    }
  }
}

provider "oci" {
  region = var.region
}

data "oci_identity_availability_domains" "ads" {
  compartment_id = var.compartment_ocid
}

data "oci_core_vcns" "existing" {
  compartment_id = var.compartment_ocid
  display_name   = var.vcn_display_name
  state          = "AVAILABLE"
}

data "oci_core_subnets" "public" {
  compartment_id = var.compartment_ocid
  vcn_id         = data.oci_core_vcns.existing.virtual_networks[0].id
  display_name   = var.subnet_display_name
  state          = "AVAILABLE"
}

# Importante: la imagen se elige por SO, versión y shape.
# El filtro por shape descarta imágenes ARM si el shape es x86_64.
data "oci_core_images" "selected" {
  compartment_id           = var.compartment_ocid
  operating_system         = var.image_os
  operating_system_version = var.image_version
  shape                    = var.shape
  sort_by                  = "TIMECREATED"
  sort_order               = "DESC"
  state                    = "AVAILABLE"
}

resource "oci_core_instance" "gestion" {
  availability_domain = data.oci_identity_availability_domains.ads.availability_domains[var.availability_domain_index].name
  compartment_id      = var.compartment_ocid
  display_name        = var.instance_name
  shape               = var.shape

  source_details {
    source_type = "image"
    source_id   = data.oci_core_images.selected.images[0].id
  }

  create_vnic_details {
    subnet_id        = data.oci_core_subnets.public.subnets[0].id
    assign_public_ip = true
    display_name     = "${var.instance_name}-vnic"
  }

  metadata = {
    ssh_authorized_keys = var.ssh_public_key
  }
}
