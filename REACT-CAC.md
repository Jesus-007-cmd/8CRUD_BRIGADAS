# Recorridos de Seguridad e Higiene: React y varios CAC

Versión de piloto con registros ficticios. Esta aplicación no sustituye el acta, las firmas, la verificación real ni los criterios de la comisión. No incluye fotografías reales, nombres, credenciales ni formatos internos.

## Probar en Windows

1. Extrae la carpeta completa. Abre esa carpeta en VS Code.
2. En una terminal, entra en `frontend`, ejecuta `npm ci` y luego `npm run dev`. Abre la URL que imprima Vite.
3. Empieza en modo local. Elige **Demo Norte** o **Demo Sur**, el mes y el formato. Los resultados de un CAC nunca se copian a otro y el mes nuevo empieza sin verificar. Las fotos se guardan solo en este navegador.
4. Para probar dos usuarios ficticios, en otra terminal ejecuta `cd backend`, `py demo.py`. Copia una de las claves temporales que aparecen **en tu terminal**, no en chat ni en Git.
5. Copia `frontend/.env.example` a `frontend/.env.local` y vuelve a iniciar Vite. Elige **Conectado (servidor)**, pega la clave, elige el periodo, pulsa Cargar y cuando corresponda pulsa Guardar. La conexión de demostración comparte metadatos del recorrido, **no fotos**. Al detener `demo.py`, se borran esa base de prueba y las claves.
6. Para plantillas, desde la raíz ejecuta `py -m pip install -r tools/plantillas/requirements.txt` y `py tools/plantillas/plantillas.py`. Abre el editor local en `http://127.0.0.1:8765/`. Puedes copiar campos del JSON a un borrador DOCX/XLSX. Limpieza .xls requiere una copia convertida y comprobada. No se generan firmas ni se marca cumplimiento desde el archivo.

## Dónde corregir un formato

`frontend/src/formats/` tiene un archivo por formato:
- `extintores.js`: extintores (XLSX).
- `humo.js` y `lamparas.js`: detectores y lámparas (DOCX).
- `senales.js`: señalización (DOCX).
- `banos.js`, `comedor.js`, `locativas.js`, `estantes.js`, `escaleras.js`: las cinco bitácoras XLSX restantes.
- `limpieza.js`: XLS antiguo, con checklist activo y conversión requerida para editarlo.

Ahí cambias instrucciones, puntos que observar y datos de plantilla. La ficha, las fotos y los temas se comparten en `src/components/`; las correcciones generales van allí. El frontend usa React y Vite. El editor de formatos y la API usan Python.

## Render, sin tocar ElephanthIA

Usa el mismo espacio de Render si el propietario lo confirma, con **servicio y base distintos** para este proyecto. `render.piloto.example.yaml` es un ejemplo validable, no está activado. No debe importarse con datos de trabajo. Render advierte que la base gratuita vence a los 30 días y que archivos locales de un servicio gratuito no son permanentes: https://render.com/docs/free.

- `SYH_ACCESS_JSON`: configuración en secreto de los CAC y usuarios, con claves largas aleatorias verificadas por SHA-256. La app no trae usuarios ni contraseñas de producción. `backend/demo.py` muestra el esquema con claves temporales; no reutilizar la demo en producción. Para un piloto real, validar identidad corporativa, altas/bajas y política de credenciales.
- `SYH_ALLOWED_ORIGINS`: origen HTTPS exacto del frontend. No usar comodín. Un auditor solo lee los CAC asignados; un inspector solo escribe en los CAC asignados. En caso de conflicto no se sobrescribe la revisión existente.
- `DATABASE_URL`: URL interna de una base separada, en la misma región que el servicio. En Render la API no arranca con SQLite si falta PostgreSQL.
- Los metadatos se guardan por CAC, periodo y revisión. Se registra quién y cuándo escribió cada revisión. No se conserva una copia de todo el contenido anterior; no es una bitácora inmutable de auditoría.
- Las fotos no se envían al backend. Para evidencias reales y auditorías del CAC, falta autorización interna, proveedor privado de archivos, acceso corporativo, conservación y respaldos. No publicar ni crear recursos de pago antes de acordar eso.

`netlify.toml` prepara un frontend estático. Si se publica, usar únicamente la demo ficticia hasta que exista un entorno privado aprobado. El encabezado noindex no es un control de acceso.
