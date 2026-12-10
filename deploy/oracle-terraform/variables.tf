variable "compartment_ocid" {
  description = "OCID del compartment raíz (tenancy). Copialo desde Profile -> Tenancy."
  type        = string
}

variable "region" {
  description = "Región OCI."
  type        = string
  default     = "sa-vinhedo-1"
}

variable "instance_name" {
  description = "Nombre de la instancia."
  type        = string
  default     = "gestion-prod"
}

variable "shape" {
  description = "Shape Always Free. E2.1.Micro es x86_64."
  type        = string
  default     = "VM.Standard.E2.1.Micro"
}

variable "image_os" {
  description = "Sistema operativo de la imagen."
  type        = string
  default     = "Oracle Linux"
}

variable "image_version" {
  description = "Versión del sistema operativo."
  type        = string
  default     = "9"
}

variable "availability_domain_index" {
  description = "Índice del Availability Domain (0 = AD-1)."
  type        = number
  default     = 0
}

variable "vcn_display_name" {
  description = "Nombre exacto de la VCN existente."
  type        = string
  default     = "vcn-gestion"
}

variable "subnet_display_name" {
  description = "Nombre exacto de la subnet pública existente."
  type        = string
  default     = "public subnet-vcn-gestion"
}

variable "ssh_public_key" {
  description = "Clave pública SSH (contenido completo, empieza con ssh-ed25519)."
  type        = string
}
