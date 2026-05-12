async function cargarHealth() {
    try {
        const respuesta = await fetch("/api/health");
        const data = await respuesta.json();

        document.getElementById("apiProveedores").textContent =
            data.api_proveedores === 200 ? "Conectada - HTTP 200" : "Error";

        document.getElementById("apiVentas").textContent =
            data.api_ventas === 200 ? "Conectada - HTTP 200" : "Error";

        document.getElementById("apiStock").textContent =
            data.api_stock === 200 ? "Conectada - HTTP 200" : "Error";

        document.getElementById("estadoRespaldo").textContent =
            data.bd_principal && data.bd_respaldo
                ? "BD principal y respaldo activas"
                : "Revisar bases de datos";

    } catch (error) {
        console.error("Error cargando health:", error);
    }
}

async function cargarDashboard() {
    try {
        const respuesta = await fetch("/api/dashboard");
        const data = await respuesta.json();

        const resumen = data.resumen;

        document.getElementById("totalRegistros").textContent = resumen.total_registros;
        document.getElementById("totalAlertas").textContent = resumen.total_alertas;
        document.getElementById("totalMetricas").textContent = resumen.total_metricas;

        cargarMetricas(data.metricas);
        cargarTablaRegistros(resumen.ultimos_registros);
        cargarAlertas(resumen.alertas);
        cargarMulticloud(data.multicloud);

    } catch (error) {
        console.error("Error cargando dashboard:", error);
    }
}

function cargarMetricas(metricas) {
    if (!metricas || metricas.length === 0) {
        return;
    }

    const mapa = {};

    metricas.forEach(metrica => {
        mapa[metrica.nombre] = metrica;
    });

    actualizarMetrica("metricaCobertura", mapa["Cobertura de stock"]);
    actualizarMetrica("metricaConsumo", mapa["Ratio de consumo diario"]);
    actualizarMetrica("metricaTicket", mapa["Ticket promedio por sucursal"]);
    actualizarMetrica("metricaVentaHora", mapa["Venta promedio por hora"]);
    actualizarMetrica("metricaRotacion", mapa["Tasa de rotación por producto"]);
    actualizarMetrica("metricaDesabasto", mapa["Alerta de desabasto"]);
}

function actualizarMetrica(id, metrica) {
    if (!metrica) return;

    const contenedor = document.getElementById(id);

    if (!contenedor) return;

    contenedor.querySelector("strong").textContent = metrica.valor;
    contenedor.querySelector("p").textContent = metrica.descripcion;
}

function cargarTablaRegistros(registros) {
    const tabla = document.getElementById("tablaRegistros");
    tabla.innerHTML = "";

    if (!registros || registros.length === 0) {
        tabla.innerHTML = `
            <tr>
                <td colspan="3">No existen registros sincronizados.</td>
            </tr>
        `;
        return;
    }

    registros.forEach(registro => {
        const fila = document.createElement("tr");

        fila.innerHTML = `
            <td>${registro.tipo_api}</td>
            <td>${registro.endpoint}</td>
            <td>${registro.fecha}</td>
        `;

        tabla.appendChild(fila);
    });
}

function cargarAlertas(alertas) {
    const contenedor = document.getElementById("listaAlertas");
    contenedor.innerHTML = "";

    if (!alertas || alertas.length === 0) {
        contenedor.innerHTML = "<p>No hay alertas detectadas.</p>";
        return;
    }

    alertas.forEach(alerta => {
        const item = document.createElement("div");
        item.className = "alert-item";

        item.innerHTML = `
            <strong>${alerta.estado.toUpperCase()}</strong>
            <p>${alerta.mensaje}</p>
            <small>${alerta.fecha}</small>
        `;

        contenedor.appendChild(item);
    });
}

function cargarMulticloud(multicloud) {
    if (!multicloud) return;

    const contenedor = document.getElementById("estadoMulticloud");

    if (!contenedor) return;

    contenedor.innerHTML = `
        <div class="cloud-status-item">
            <span>Repositorio primario</span>
            <strong>${multicloud.repositorio_primario}</strong>
        </div>

        <div class="cloud-status-item">
            <span>Repositorio respaldo</span>
            <strong>${multicloud.repositorio_respaldo}</strong>
        </div>

        <div class="cloud-status-item">
            <span>Modo de continuidad</span>
            <strong>${multicloud.modo}</strong>
        </div>

        <div class="cloud-status-item">
            <span>RTO</span>
            <strong>${multicloud.rto}</strong>
        </div>

        <div class="cloud-status-item">
            <span>RPO</span>
            <strong>${multicloud.rpo}</strong>
        </div>

        <div class="cloud-status-item">
            <span>Última revisión</span>
            <strong>${multicloud.ultima_revision}</strong>
        </div>
    `;
}

async function sincronizarDatos() {
    const boton = document.querySelector("button");
    boton.textContent = "Sincronizando...";
    boton.disabled = true;

    try {
        await fetch("/api/sincronizar");
        await cargarHealth();
        await cargarDashboard();

        boton.textContent = "Sincronización completa";

        setTimeout(() => {
            boton.textContent = "Sincronizar APIs";
            boton.disabled = false;
        }, 2000);

    } catch (error) {
        console.error("Error sincronizando:", error);
        boton.textContent = "Error al sincronizar";
        boton.disabled = false;
    }
}

cargarHealth();
cargarDashboard();

setInterval(() => {
    cargarHealth();
    cargarDashboard();
}, 30000);