---
name: "Base de datos"
about: Modelos, campos, migraciones o admin de Django
title: "[DB] "
labels: ["base-de-datos"]
---

**Módulo:** Base de datos · **Depende de:** — · **Bloquea:** —

## De dónde sale

<!-- Qué lo motiva y dónde está: backend/salas/models.py, admin.py, serializers.py… Ej: "Para filtrar por servicios necesitamos guardarlos". -->

-

## Qué hay que hacer

-

## Cambios en el modelo

<!-- Borrá las filas que no apliquen. Tipo: CharField, IntegerField, ManyToMany, ForeignKey… -->

| Modelo | Campo | Antes | Después | ¿Obligatorio? |
| ------ | ----- | ----- | ------- | ------------- |
| Sala   |       | —     |         | Sí / No       |

**¿Modelo nuevo?** No / Sí → nombre y relación con `Sala`:

## Criterios de aceptación

- [ ] `python manage.py makemigrations` y `migrate` corren sin errores sobre la base actual.
- [ ] Las salas que ya existían siguen apareciendo en el mapa.
- [ ] Las salas pendientes o rechazadas no salen por la API pública.
- [ ] Ninguna clave ni contraseña quedó en el código.
- [ ]
