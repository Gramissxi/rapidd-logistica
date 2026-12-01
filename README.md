# Rapidd Logística

## Probar en local

Desde la carpeta del proyecto, ejecutá `python server.py` (en Windows también podés usar `py server.py`) y abrí http://localhost:8000.

Sin clave, escribí **zelarra** para ver calles ficticias de ejemplo en distintos distritos. Elegí **Zelarrayán, Flores, CABA**, agregá **1375** en el espacio antes de la coma y elegí la dirección sugerida. También podés buscar **San Martín 500**. Como segundo punto podés usar **Rafael Obligado 500** o **Rivadavia 6300**. Ambos campos usan el mismo autocompletado y muestran las sugerencias en un desplegable. Las direcciones y distancias de este modo son datos de prueba.

Para probar direcciones y rutas reales, creá una clave en [Geoapify](https://myprojects.geoapify.com/), configurala en la terminal y reiniciá el servidor:

- PowerShell: `$env:GEOAPIFY_API_KEY = "tu_clave"; py server.py`
- Git Bash en Windows: `GEOAPIFY_API_KEY="tu_clave" py server.py`
- macOS o Linux: `GEOAPIFY_API_KEY="tu_clave" python3 server.py`

La clave queda del lado del servidor. Las consultas se envían a Geoapify. Confirmá sus cuotas y condiciones antes de publicar. El servidor de este prototipo escucha solamente en localhost y está pensado para desarrollo.

## Decisiones y avances

- HTML, CSS, JavaScript y servidor local Python sin dependencias externas. Geoapify es el proveedor integrado para evaluar porque reúne autocompletado y cálculo de rutas en una misma cuenta. Su plan gratuito tiene cuotas y condiciones de atribución.
- El autocompletado busca desde tres caracteres, incluso sin altura, y distingue distrito o localidad. Al elegir una calle se completa el distrito y se pide agregar la numeración. Para cotizar se debe seleccionar el domicilio con altura devuelto por el proveedor. La búsqueda se limita a Provincia de Buenos Aires y CABA. Si el autocompletado no encuentra la altura, consultamos también el buscador de direcciones completas de Geoapify. La coincidencia refleja la base cartográfica y la cobertura disponible.
- La tarifa usa los kilómetros por ruta cuando hay una clave configurada. Los precios y plazos siguen siendo de prueba y se editan en `config.js`.
- Se mantiene la fecha de retiro opcional. Si una dirección no aparece o falla el cálculo de ruta, la consulta por WhatsApp incluye las direcciones ingresadas. Hasta configurar el número comercial, cada botón muestra una vista previa del mensaje.

- La consulta para comercios y empresas aparece en una franja propia debajo del hero. El hero centra el texto principal sobre el cotizador, con los campos en una fila en escritorio. Los estilos están integrados en `index.html`.

## Pendientes

- Probar con una clave y una muestra de domicilios reales de Provincia y CABA antes de decidir el proveedor definitivo.
- Incorporar el logo, validar cobertura, tarifas, plazos, contacto y entregas recurrentes. Vincular el repositorio a GitHub.
