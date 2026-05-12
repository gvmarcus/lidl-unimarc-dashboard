import os
import json
import sqlite3
from datetime import datetime
from flask import Flask, render_template, jsonify
import requests
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

DB_PRINCIPAL = "database/registros.db"
DB_RESPALDO = "database/respaldo.db"

PROVEEDORES_URL = os.getenv("PROVEEDORES_URL")
VENTAS_URL = os.getenv("VENTAS_URL")
STOCK_URL = os.getenv("STOCK_URL")

PROVEEDORES_TOKEN = os.getenv("PROVEEDORES_TOKEN")
VENTAS_TOKEN = os.getenv("VENTAS_TOKEN")
STOCK_TOKEN = os.getenv("STOCK_TOKEN")


# ============================================================
# BASE DE DATOS
# ============================================================

def conectar_bd(ruta):
    return sqlite3.connect(ruta)


def crear_tablas():
    os.makedirs("database", exist_ok=True)

    for db in [DB_PRINCIPAL, DB_RESPALDO]:
        conexion = conectar_bd(db)
        cursor = conexion.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS registros_api (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tipo_api TEXT NOT NULL,
                endpoint TEXT NOT NULL,
                fecha_registro TEXT NOT NULL,
                datos_json TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alertas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                producto TEXT,
                sucursal TEXT,
                estado TEXT,
                mensaje TEXT,
                fecha_registro TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS metricas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                valor TEXT NOT NULL,
                descripcion TEXT,
                fecha_registro TEXT NOT NULL
            )
        """)

        conexion.commit()
        conexion.close()


def guardar_registro(db, tipo_api, endpoint, datos):
    conexion = conectar_bd(db)
    cursor = conexion.cursor()

    cursor.execute("""
        INSERT INTO registros_api (tipo_api, endpoint, fecha_registro, datos_json)
        VALUES (?, ?, ?, ?)
    """, (
        tipo_api,
        endpoint,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        json.dumps(datos, ensure_ascii=False)
    ))

    conexion.commit()
    conexion.close()


def limpiar_metricas_actuales(db):
    conexion = conectar_bd(db)
    cursor = conexion.cursor()
    cursor.execute("DELETE FROM metricas")
    conexion.commit()
    conexion.close()


def limpiar_alertas_actuales(db):
    conexion = conectar_bd(db)
    cursor = conexion.cursor()
    cursor.execute("DELETE FROM alertas")
    conexion.commit()
    conexion.close()


def guardar_metrica(db, nombre, valor, descripcion):
    conexion = conectar_bd(db)
    cursor = conexion.cursor()

    cursor.execute("""
        INSERT INTO metricas (nombre, valor, descripcion, fecha_registro)
        VALUES (?, ?, ?, ?)
    """, (
        nombre,
        str(valor),
        descripcion,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    conexion.commit()
    conexion.close()


def guardar_alerta(db, producto, sucursal, estado, mensaje):
    conexion = conectar_bd(db)
    cursor = conexion.cursor()

    cursor.execute("""
        INSERT INTO alertas (producto, sucursal, estado, mensaje, fecha_registro)
        VALUES (?, ?, ?, ?, ?)
    """, (
        producto,
        sucursal,
        estado,
        mensaje,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    conexion.commit()
    conexion.close()


# ============================================================
# CONSUMO DE APIS
# ============================================================

def consumir_api(url, token, parametros=None):
    headers = {
        "Authorization": f"Bearer {token}"
    }

    try:
        respuesta = requests.get(
            url,
            headers=headers,
            params=parametros,
            timeout=20
        )

        try:
            data = respuesta.json()
        except Exception:
            data = {
                "error": True,
                "mensaje": "La API no devolvió JSON válido",
                "texto": respuesta.text
            }

        return {
            "ok": respuesta.status_code == 200,
            "status_code": respuesta.status_code,
            "data": data
        }

    except Exception as error:
        return {
            "ok": False,
            "status_code": 500,
            "data": {
                "error": True,
                "mensaje": str(error)
            }
        }


# ============================================================
# FUNCIONES DE APOYO PARA EXTRAER DATOS
# ============================================================

def buscar_valores_por_clave(obj, clave_buscada):
    encontrados = []

    if isinstance(obj, dict):
        for clave, valor in obj.items():
            if clave == clave_buscada:
                encontrados.append(valor)

            encontrados.extend(buscar_valores_por_clave(valor, clave_buscada))

    elif isinstance(obj, list):
        for item in obj:
            encontrados.extend(buscar_valores_por_clave(item, clave_buscada))

    return encontrados


def buscar_productos(obj):
    productos = []

    if isinstance(obj, dict):
        if "producto" in obj or "nombre" in obj:
            productos.append(obj)

        for valor in obj.values():
            productos.extend(buscar_productos(valor))

    elif isinstance(obj, list):
        for item in obj:
            productos.extend(buscar_productos(item))

    return productos


def numero_seguro(valor):
    try:
        if isinstance(valor, str):
            valor = (
                valor.replace("$", "")
                .replace(".", "")
                .replace(",", ".")
                .replace("%", "")
            )
        return float(valor)
    except Exception:
        return 0


def formatear_clp(valor):
    try:
        valor = int(round(float(valor), 0))
        return "$" + f"{valor:,}".replace(",", ".")
    except Exception:
        return "$0"


# ============================================================
# SINCRONIZACIÓN DE APIS
# ============================================================

def sincronizar_proveedores():
    proveedores = ["lacteos", "aves", "vacunos", "vegetales"]
    resultados = []
    datos_completos = {}

    for proveedor in proveedores:
        respuesta = consumir_api(
            PROVEEDORES_URL,
            PROVEEDORES_TOKEN,
            {"proveedor": proveedor}
        )

        endpoint = f"{PROVEEDORES_URL}?proveedor={proveedor}"

        guardar_registro(DB_PRINCIPAL, "proveedores", endpoint, respuesta)
        guardar_registro(DB_RESPALDO, "proveedores", endpoint, respuesta)

        datos_completos[proveedor] = respuesta

        resultados.append({
            "proveedor": proveedor,
            "estado": respuesta["status_code"]
        })

    return resultados, datos_completos


def sincronizar_ventas():
    respuesta = consumir_api(
        VENTAS_URL,
        VENTAS_TOKEN,
        {
            "sucursal": "todas",
            "resumen": "1"
        }
    )

    endpoint = f"{VENTAS_URL}?sucursal=todas&resumen=1"

    guardar_registro(DB_PRINCIPAL, "ventas", endpoint, respuesta)
    guardar_registro(DB_RESPALDO, "ventas", endpoint, respuesta)

    return respuesta


def sincronizar_stock():
    respuesta = consumir_api(
        STOCK_URL,
        STOCK_TOKEN,
        {
            "vista": "local",
            "sucursal": "todas"
        }
    )

    endpoint = f"{STOCK_URL}?vista=local&sucursal=todas"

    guardar_registro(DB_PRINCIPAL, "stock", endpoint, respuesta)
    guardar_registro(DB_RESPALDO, "stock", endpoint, respuesta)

    detectar_alertas_stock(respuesta)

    return respuesta


# ============================================================
# ALERTAS DE STOCK
# ============================================================

def detectar_alertas_stock(respuesta_stock):
    data = respuesta_stock.get("data", {})
    productos = buscar_productos(data)

    alertas_detectadas = []

    for item in productos:
        estado = str(item.get("estado", "")).lower()
        producto = item.get("producto") or item.get("nombre") or "Producto no identificado"
        sucursal = item.get("sucursal") or item.get("codigo") or "Sucursal no identificada"
        stock_actual = item.get("stock_actual", "")

        if estado in ["crítico", "critico", "bajo", "agotado"]:
            mensaje = (
                f"{producto} se encuentra en estado {estado}. "
                f"Stock actual: {stock_actual}. Revisar reposición."
            )

            alertas_detectadas.append({
                "producto": producto,
                "sucursal": sucursal,
                "estado": estado,
                "mensaje": mensaje
            })

    if not alertas_detectadas:
        texto_json = json.dumps(data, ensure_ascii=False).lower()

        if "crítico" in texto_json or "critico" in texto_json:
            alertas_detectadas.append({
                "producto": "Producto crítico",
                "sucursal": "Todas las sucursales",
                "estado": "crítico",
                "mensaje": "Se detectó al menos un producto en estado crítico. Requiere reposición urgente."
            })

        if "bajo" in texto_json:
            alertas_detectadas.append({
                "producto": "Producto bajo",
                "sucursal": "Todas las sucursales",
                "estado": "bajo",
                "mensaje": "Se detectó al menos un producto con stock bajo. Se recomienda revisar reposición."
            })

    for alerta in alertas_detectadas:
        guardar_alerta(
            DB_PRINCIPAL,
            alerta["producto"],
            alerta["sucursal"],
            alerta["estado"],
            alerta["mensaje"]
        )

        guardar_alerta(
            DB_RESPALDO,
            alerta["producto"],
            alerta["sucursal"],
            alerta["estado"],
            alerta["mensaje"]
        )


# ============================================================
# CÁLCULO DE MÉTRICAS REALES
# ============================================================

def calcular_metricas_reales(datos_proveedores, datos_ventas, datos_stock):
    limpiar_metricas_actuales(DB_PRINCIPAL)
    limpiar_metricas_actuales(DB_RESPALDO)

    data_ventas = datos_ventas.get("data", {})
    data_stock = datos_stock.get("data", {})

    productos_stock = buscar_productos(data_stock)

    total_vendidas = sum(
        numero_seguro(v)
        for v in buscar_valores_por_clave(data_stock, "vendidas_hoy")
    )

    total_stock_actual = sum(
        numero_seguro(v)
        for v in buscar_valores_por_clave(data_stock, "stock_actual")
    )

    tickets = [
        numero_seguro(v)
        for v in buscar_valores_por_clave(data_ventas, "ticket_promedio")
        if numero_seguro(v) > 0
    ]

    ventas_clp = [
        numero_seguro(v)
        for v in buscar_valores_por_clave(data_ventas, "total_venta_clp")
        if numero_seguro(v) > 0
    ]

    transacciones = [
        numero_seguro(v)
        for v in buscar_valores_por_clave(data_ventas, "transacciones")
        if numero_seguro(v) > 0
    ]

    stocks_proveedores = []

    for proveedor, respuesta in datos_proveedores.items():
        data = respuesta.get("data", {})
        stocks_proveedores.extend([
            numero_seguro(v)
            for v in buscar_valores_por_clave(data, "stock_disponible")
            if numero_seguro(v) > 0
        ])

    total_stock_proveedor = sum(stocks_proveedores)

    # 1. Cobertura de stock
    if total_vendidas > 0:
        cobertura = round(total_stock_actual / total_vendidas, 1)
        cobertura_valor = f"{cobertura} días"
    else:
        cobertura_valor = "Sin ventas registradas"

    # 2. Ratio consumo diario
    if total_stock_proveedor > 0 and total_vendidas > 0:
        ratio_consumo = round((total_vendidas / total_stock_proveedor) * 100, 1)
        ratio_consumo_valor = f"{ratio_consumo}%"
    else:
        ratio_consumo_valor = "No disponible"

    # 3. Ticket promedio
    if tickets:
        ticket_promedio = sum(tickets) / len(tickets)
        ticket_valor = formatear_clp(ticket_promedio)
    else:
        total_venta = sum(ventas_clp)
        total_transacciones = sum(transacciones)

        if total_transacciones > 0:
            ticket_valor = formatear_clp(total_venta / total_transacciones)
        else:
            ticket_valor = "No disponible"

    # 4. Venta promedio por hora
    total_venta_dia = sum(ventas_clp)

    if total_venta_dia > 0:
        venta_hora = total_venta_dia / 8
        venta_hora_valor = f"{formatear_clp(venta_hora)}/h"
    else:
        venta_hora_valor = "No disponible"

    # 5. Tasa de rotación
    if total_stock_actual > 0 and total_vendidas > 0:
        rotacion = round((total_vendidas / total_stock_actual) * 100, 1)
        rotacion_valor = f"{rotacion}%"
    else:
        rotacion_valor = "No disponible"

    # 6. Alerta de desabasto
    estados = []

    for producto in productos_stock:
        estado = str(producto.get("estado", "")).lower()
        if estado:
            estados.append(estado)

    if "agotado" in estados:
        alerta_valor = "Agotado"
        alerta_desc = "Existe al menos un producto agotado. Requiere acción inmediata."
    elif "crítico" in estados or "critico" in estados:
        alerta_valor = "Crítico"
        alerta_desc = "Existe al menos un producto en estado crítico. Se debe reponer con urgencia."
    elif "bajo" in estados:
        alerta_valor = "Bajo"
        alerta_desc = "Existen productos con stock bajo. Se recomienda programar reposición."
    else:
        alerta_valor = "Normal"
        alerta_desc = "No se detectan productos críticos en la última consulta."

    metricas = [
        {
            "nombre": "Cobertura de stock",
            "valor": cobertura_valor,
            "descripcion": "Días estimados que alcanza el stock actual de sucursales según las ventas registradas."
        },
        {
            "nombre": "Ratio de consumo diario",
            "valor": ratio_consumo_valor,
            "descripcion": "Porcentaje de consumo comparando ventas del día contra stock disponible de proveedores."
        },
        {
            "nombre": "Ticket promedio por sucursal",
            "valor": ticket_valor,
            "descripcion": "Promedio de compra por cliente según la API de ventas."
        },
        {
            "nombre": "Venta promedio por hora",
            "valor": venta_hora_valor,
            "descripcion": "Promedio estimado de venta por hora para apoyar planificación de reposición."
        },
        {
            "nombre": "Tasa de rotación por producto",
            "valor": rotacion_valor,
            "descripcion": "Porcentaje de unidades vendidas en relación con el stock actual disponible."
        },
        {
            "nombre": "Alerta de desabasto",
            "valor": alerta_valor,
            "descripcion": alerta_desc
        }
    ]

    for metrica in metricas:
        guardar_metrica(
            DB_PRINCIPAL,
            metrica["nombre"],
            metrica["valor"],
            metrica["descripcion"]
        )

        guardar_metrica(
            DB_RESPALDO,
            metrica["nombre"],
            metrica["valor"],
            metrica["descripcion"]
        )

    return metricas


# ============================================================
# LECTURA DE DATOS PARA DASHBOARD
# ============================================================

def obtener_metricas():
    conexion = conectar_bd(DB_PRINCIPAL)
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT nombre, valor, descripcion, fecha_registro
        FROM metricas
        ORDER BY id ASC
    """)

    filas = cursor.fetchall()
    conexion.close()

    return [
        {
            "nombre": fila[0],
            "valor": fila[1],
            "descripcion": fila[2],
            "fecha": fila[3]
        }
        for fila in filas
    ]


def obtener_resumen_bd():
    conexion = conectar_bd(DB_PRINCIPAL)
    cursor = conexion.cursor()

    cursor.execute("SELECT COUNT(*) FROM registros_api")
    total_registros = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM alertas")
    total_alertas = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM metricas")
    total_metricas = cursor.fetchone()[0]

    cursor.execute("""
        SELECT tipo_api, endpoint, fecha_registro
        FROM registros_api
        ORDER BY id DESC
        LIMIT 10
    """)

    ultimos_registros = cursor.fetchall()

    cursor.execute("""
        SELECT producto, sucursal, estado, mensaje, fecha_registro
        FROM alertas
        ORDER BY id DESC
        LIMIT 10
    """)

    alertas = cursor.fetchall()

    conexion.close()

    return {
        "total_registros": total_registros,
        "total_alertas": total_alertas,
        "total_metricas": total_metricas,
        "ultimos_registros": [
            {
                "tipo_api": fila[0],
                "endpoint": fila[1],
                "fecha": fila[2]
            }
            for fila in ultimos_registros
        ],
        "alertas": [
            {
                "producto": fila[0],
                "sucursal": fila[1],
                "estado": fila[2],
                "mensaje": fila[3],
                "fecha": fila[4]
            }
            for fila in alertas
        ]
    }


def obtener_estado_multicloud():
    return {
        "repositorio_primario": "Oracle Cloud / registros.db activo",
        "repositorio_respaldo": "AWS Cloud / respaldo.db activo",
        "modo": "Warm Backup",
        "rto": "< 1 hora",
        "rpo": "< 15 minutos",
        "bd_principal": os.path.exists(DB_PRINCIPAL),
        "bd_respaldo": os.path.exists(DB_RESPALDO),
        "ultima_revision": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }


# ============================================================
# RUTAS FLASK
# ============================================================

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/sincronizar")
def sincronizar():
    crear_tablas()

    limpiar_alertas_actuales(DB_PRINCIPAL)
    limpiar_alertas_actuales(DB_RESPALDO)

    proveedores, datos_proveedores = sincronizar_proveedores()
    ventas = sincronizar_ventas()
    stock = sincronizar_stock()

    metricas = calcular_metricas_reales(datos_proveedores, ventas, stock)

    resumen = obtener_resumen_bd()

    return jsonify({
        "mensaje": "Sincronización completada correctamente",
        "proveedores": proveedores,
        "ventas_status": ventas["status_code"],
        "stock_status": stock["status_code"],
        "metricas": metricas,
        "resumen_bd": resumen,
        "multicloud": obtener_estado_multicloud(),
        "respaldo": "Los datos fueron guardados en registros.db y respaldo.db"
    })


@app.route("/api/dashboard")
def dashboard():
    crear_tablas()

    return jsonify({
        "estado": "ok",
        "resumen": obtener_resumen_bd(),
        "metricas": obtener_metricas(),
        "multicloud": obtener_estado_multicloud()
    })


@app.route("/api/health")
def health_check():
    crear_tablas()

    proveedores = consumir_api(PROVEEDORES_URL, PROVEEDORES_TOKEN)
    ventas = consumir_api(VENTAS_URL, VENTAS_TOKEN)
    stock = consumir_api(STOCK_URL, STOCK_TOKEN)

    return jsonify({
        "estado_general": "activo",
        "api_proveedores": proveedores["status_code"],
        "api_ventas": ventas["status_code"],
        "api_stock": stock["status_code"],
        "bd_principal": os.path.exists(DB_PRINCIPAL),
        "bd_respaldo": os.path.exists(DB_RESPALDO),
        "fecha_revision": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })


# ============================================================
# INICIO DE LA APLICACIÓN
# ============================================================

if __name__ == "__main__":
    crear_tablas()
    app.run(debug=True, host="0.0.0.0", port=5000)