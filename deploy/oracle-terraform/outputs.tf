output "instance_id" {
  description = "OCID de la instancia."
  value       = oci_core_instance.gestion.id
}

output "public_ip" {
  description = "IP pública para SSH."
  value       = oci_core_instance.gestion.public_ip
}

output "image_name" {
  description = "Imagen elegida por Terraform."
  value       = data.oci_core_images.selected.images[0].display_name
}

output "image_id" {
  description = "OCID de la imagen elegida."
  value       = data.oci_core_images.selected.images[0].id
}
