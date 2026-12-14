# Recorridos · Seguridad e higiene

Prototipo local del programa de brigadas. La entrada anterior sigue disponible en `brigadas.html`; no se modificaron sus recursos.

## Arranque local con editor de formatos
```sh
python -m pip install -r tools/plantillas/requirements.txt
python iniciar.py
```
Abre http://127.0.0.1:8768/. El editor local de Word y Excel se abre desde el
resumen del recorrido o directamente en http://127.0.0.1:8765/. Carga una
plantilla de tu equipo y, si quieres, el JSON exportado por el recorrido.
Así puedes copiar campos a un borrador sin tener que volver a teclear el
periodo, la ubicación o una nota. No se copian firmas ni resultados de
cumplimiento. Se conservan las fórmulas; las plantillas .xls antiguas no son
compatibles sin convertir y verificar una copia. No incluye documentos reales.

## Arranque solo del recorrido
```sh
python -m http.server 8768 --bind 127.0.0.1
```
Abre http://127.0.0.1:8768/. Usa siempre la misma dirección y perfil de navegador. El puerto forma parte de la ubicación de los datos locales.

1. Elige el mes y abre una de las diez secciones.
2. Los puntos iniciales son ficticios. Al abrir un mes nuevo, los nombres y ubicaciones se precargan del mes anterior si existe. Todos empiezan en **No verificado**, sin copiar notas, fechas ni fotografías. Cambia nombre o ubicación y agrega los puntos necesarios. Si editas la identificación después de revisar un punto, vuelve a **No verificado**.
3. Marca **Lo revisé en sitio y no encontré cambios** solo después de la inspección. También puedes registrar un hallazgo o indicar «No aplica»; anota el motivo.
4. La foto de referencia es distinta de la evidencia del recorrido. Puedes tomar una foto, seleccionar otra o descargar la actual. Las imágenes no van en el resumen impreso ni en el JSON. Se almacenan en IndexedDB local, no en la nube.
5. **Ver resumen** consolida el registro del periodo. **Descargar JSON** incluye los campos y fechas, no las fotos. **Imprimir resumen** genera una vista de trabajo, no un acta oficial.

Si se borran los datos del navegador, se pierde el registro local. Exporta el JSON y descarga las fotos por separado. No uses evidencias sensibles en dispositivos compartidos. No se incluyeron formatos, sitios, firmas, nombres ni fotografías reales en el código.

## Prueba
`node --check js/recorridos.js`; con Playwright para Python y Chromium instalado, `CHROMIUM=/ruta/chrome python tests/smoke.py`.

## Futuro
API con autenticación, permisos por sitio y vista de auditor de solo lectura. Datos en base persistente y fotos en almacenamiento privado, con registro de cambios. No se hizo despliegue ni se generó una revisión oficial.

Sin Chromium se puede usar la simulación DOM: instala `jsdom` y `fake-indexeddb` en un entorno de pruebas y ejecuta `node tests/smoke-dom.cjs` desde la raíz. Esta prueba verifica interacciones y guardado simulado, no la cámara ni la impresión del dispositivo.
