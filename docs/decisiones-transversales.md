# Decisiones transversales del proyecto

Este documento recoge decisiones de producto y arquitectura que sirven como referencia para la
documentación del proyecto y para futuras tareas. No es una especificación SDD ni sustituye los
requisitos, el plan o las tareas de las features que implementen estas decisiones.

## Aislamiento multi-tenant

La decisión inicial es utilizar una **base de datos compartida con `tenant_id`** para aislar los
datos de cada empresa.

Posteriormente se estudiará si conviene evolucionar a uno de estos modelos:

- Base de datos compartida con esquemas separados.
- Una base de datos por tenant.
- Un enfoque híbrido: **Silo + Pool**.

La evaluación se hará en función del consumo de datos. Estas alternativas son posibles evoluciones,
no decisiones ya adoptadas.

## Empresa activa

- En la base de datos existe una tabla relacional entre usuarios y empresas.
- Al frontend se envían las empresas a las que pertenece el usuario.
- La empresa activa se guarda en el almacenamiento del navegador (*browser storage*).
- Si no hay una empresa activa, se muestra el panel de selección de empresas.
- En toda petición realizada en el contexto de una empresa activa se comprueba que existe un vínculo
  entre esa empresa y el usuario. El valor guardado en el navegador no sustituye esta comprobación.
- Si el vínculo no existe, se redirige nuevamente al panel de selección de empresas.

## Borrado lógico de empresas

- Al eliminar una empresa, todos sus datos se conservan durante un periodo configurable, con un
  valor predeterminado de **un año**.
- Durante ese periodo, los datos de la empresa quedan suspendidos.
- La empresa puede reactivarse mediante contacto con soporte.
- El procedimiento técnico de suspensión, reactivación y borrado definitivo después del periodo de
  conservación deberá concretarse en la feature correspondiente.

## Auditoría de cambios

- Todo cambio realizado en una empresa queda registrado en su auditoría.
- La auditoría conserva el nombre de la persona que realizó cada cambio.
- Si el usuario que realizó un cambio es eliminado, su nombre se mantiene en el registro de
  auditoría; la autoría histórica no se pierde.

## Propiedades dinámicas

Los tipos de propiedades dinámicas permitidos son:

- Cadena de texto (`string`).
- Entero (`int`).
- Número de punto flotante (`float`).
- Correo.
- Vínculo.
- Mapa.
- Imagen.
- Archivo descargable.

Cada empresa dispone de un máximo de **50 MB para los datos de sus propiedades dinámicas**.

## Roles y permisos

### Ámbito y roles

Estos roles corresponden a los usuarios de una empresa. **El soporte técnico queda fuera de este
modelo de roles.**

Los roles son mutables:

- **Administrador:** puede otorgar y remover permisos de otros usuarios dentro de la empresa.
- **Owner (dueño):** es el creador de la empresa. Define qué usuarios son administradores y cuáles
  dejan de serlo. Puede transferir su rol de dueño a otro usuario de la empresa; al hacerlo, pasa a
  ser un usuario corriente.
- **Usuario corriente:** puede hacer únicamente lo que le permiten los permisos que tiene asignados.

### Catálogo y alcance de los permisos

- El catálogo de permisos se escribe en **código**, no en la base de datos.
- Un permiso específico define una interacción que un usuario puede realizar.
- Los permisos pueden tener distinto nivel de alcance. Por ejemplo:
  - `taxonomía - editar`: permite editar en el módulo de taxonomía.
  - `taxonomía - editar datos en la planta 2`: limita la edición a un recurso concreto.
- El modelo debe dar control sobre quién puede realizar cada acción dentro de la empresa.
