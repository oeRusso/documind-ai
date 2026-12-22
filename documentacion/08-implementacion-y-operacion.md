# Capítulo 8 — Implementación y operación

El procedimiento completo, con todos los comandos, está en el
[runbook](../docs/operations/runbook.md). Este capítulo resume cómo se pone y se mantiene el sistema
en funcionamiento.

## 8.1 Entornos

| Entorno | Dónde | Herramienta | Para qué |
|---|---|---|---|
| Desarrollo | PC del autor | Podman + `compose.yaml` | Programar y probar; incluye Mailpit para ver los emails |
| Producción | VPS compartido | Docker + `compose.prod.yaml` | El sistema publicado en <https://documind.esteban-russo.com> |

Los dos usan **la misma topología** de contenedores (base, API, worker, web, Valkey, Ollama), así
que lo que funciona en la PC funciona en el servidor.

## 8.2 Ramas y versiones

- `development`: integración. Todo el trabajo se sube acá.
- `main`: estable; **lo que llega a `main` se despliega**. Se actualiza solo con un pull request
  desde `development`, con todas las pruebas de CI en verde.
- Commits con *Conventional Commits* (`feat(...)`, `fix(...)`, `docs(...)`), uno por paso chico.

## 8.3 Despliegue

Se construye en el servidor, sin registro de imágenes externo
([ADR 0013](../docs/decisions/0013-operacion-sin-nube.md)):

```mermaid
flowchart LR
    A["PR development → main<br/>(CI en verde)"] --> B["Backup previo<br/>backup.sh"]
    B --> C["deploy.sh:<br/>git pull --ff-only"]
    C --> D["Construye api, worker y web<br/>con la etiqueta del commit"]
    D --> E["migrate aplica las<br/>migraciones (Alembic)"]
    E --> F["Levanta los servicios<br/>y espera 'healthy'"]
    F --> G["Anota versión anterior → nueva<br/>en .deploy/history"]
    G --> H["Verificación: /ready,<br/>demo, una pregunta con cita"]
```

- Cada versión queda con la **etiqueta de su commit**, así la anterior sigue disponible.
- **Rollback** (`rollback.sh`): vuelve a la versión anterior **sin construir nada**, en segundos.
  Antes compara las migraciones y frena si la versión vieja espera un esquema más viejo.
- Las migraciones que cambian algo existente se hacen en dos pasos (primero agregar, después
  quitar en otra versión), para que el rollback siempre sea posible.
- Último despliegue: 22/12/2026, versión `9a5bbca` (con la migración 0009).

## 8.4 Seguridad de la operación

- **Ningún puerto abierto** a Internet salvo SSH (con clave); el tráfico entra por Cloudflare Tunnel.
- HTTPS lo termina Cloudflare; la app confía en `X-Forwarded-Proto` y toma la IP real de
  `CF-Connecting-IP` (para los límites de uso).
- **Secretos** solo en el `.env` del servidor (permisos 600), generados allá sin mostrarse. Nunca
  en el repositorio (que es público).
- Contenedores **sin root**, imágenes mínimas, límites de memoria por servicio.

## 8.5 Copias de seguridad

| Qué | Cómo | Retención |
|---|---|---|
| Base de datos completa | `pg_dump` | 7 diarias y 4 semanales |
| Archivos subidos | Volumen de documentos | Igual |
| Modelos de IA | No se guardan: se vuelven a descargar | — |

Con **restic**, cifrado. La PC descarga la copia cifrada por `rsync` (sin nube). La restauración
completa en un entorno vacío se probó el 15/11/2026: mismos documentos, mismos SHA-256, mismas
conversaciones, mismos fragmentos y RLS activo. En producción el backup corre todos los días a las 4:15 (hora del servidor)
desde el 22/12/2026; cada corrida verifica la integridad del repositorio (`restic check`) y deja su
registro en `~/documind-backups/backup.log`.

## 8.6 Monitoreo y mantenimiento

| Tarea | Frecuencia | Cómo |
|---|---|---|
| Backup | Diaria (4:15) | `cron` del usuario del deploy |
| Purga de archivos borrados | Diaria | Tarea programada del worker (30 días después del borrado) |
| Restablecer la demo | Diaria (3:30, hora argentina) | Tarea programada del worker (Celery beat) |
| Revisar métricas y alertas | Cuando hace falta | Grafana por túnel SSH (`127.0.0.1:3001`) |
| Actualizar dependencias | Semanal | Pull requests de Dependabot |
| Rotar secretos | Ante un incidente o periódicamente | Runbook §5 |

### Problemas comunes

| Síntoma | Qué mirar | Arreglo |
|---|---|---|
| Preguntar da error | Logs de la API; `ollama list` | Bajar el modelo que falte |
| Documentos trabados en "Procesando" | Logs del worker; panel de la cola | Se reencolan solos; si no, reiniciar el worker |
| Poca RAM | `free -h`, `docker stats` | Apagar el perfil de monitoreo o bajar `LLM_KEEP_ALIVE` |
| Disco lleno | `df -h`, `docker system df` | `docker image prune` (guardando las versiones para rollback) |
| Error 1033 en el navegador | `docker compose logs cloudflared` | El túnel no está conectado |

## 8.7 Manual de usuario (resumen)

1. **Entrar**: en la pantalla de inicio, email y contraseña, o "Probar la demo sin registrarte".
2. **Subir documentos** (member o superior): *Documentos* → elegir el archivo. El estado pasa de
   "Pendiente" a "Listo"; en el detalle se ve el avance.
3. **Preguntar**: *Preguntar* → escribir la pregunta y Enter. La respuesta aparece mientras se
   escribe; si tarda, la pantalla explica que el servidor no tiene GPU.
4. **Comprobar una cita**: hacer clic en `[1]`, `[2]`... Se abre el fragmento y el PDF en la página,
   con el texto resaltado.
5. **Seguir preguntando**: en la misma conversación, preguntas como "¿y en ese caso?" usan el
   contexto anterior.
6. **Valorar**: 👍 o 👎 debajo de cada respuesta; los administradores lo ven en *Analíticas*.
7. **Invitar** (admin u owner): *Miembros* → invitar por email con un rol; se puede copiar el link.
