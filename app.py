import sqlite3
import os
from flask import Flask, render_template, request, redirect, url_for

# --- Configuración ---
app = Flask(__name__)
# Nombre de tu base de datos. Se creará en la misma carpeta.
DATABASE = 'arianita.db'

# --- Funciones de la Base de Datos ---

def get_db():
    """Conecta a la base de datos SQLite."""
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row  # Permite acceder a las columnas por nombre
    return db

def init_db():
    """Crea las tablas de la base de datos si no existen."""
    if os.path.exists(DATABASE):
        # print("La base de datos ya existe.")
        return

    print("Creando la base de datos...")
    db = get_db()
    cursor = db.cursor()
    
    # 1. Tabla de Lotes (Centros de Costo)
    cursor.execute("""
    CREATE TABLE lotes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL UNIQUE
    );
    """)
    
    # 2. Tabla de Gastos (Egresos)
    cursor.execute("""
    CREATE TABLE gastos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fecha DATE NOT NULL,
        monto REAL NOT NULL,
        categoria TEXT NOT NULL,
        descripcion TEXT,
        lote_id INTEGER,
        FOREIGN KEY (lote_id) REFERENCES lotes(id)
    );
    """)
    
    # 3. Tabla de Producción (Ingresos)
    cursor.execute("""
    CREATE TABLE produccion (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fecha DATE NOT NULL,
        cantidad REAL NOT NULL,
        unidad TEXT NOT NULL,
        lote_id INTEGER NOT NULL,
        FOREIGN KEY (lote_id) REFERENCES lotes(id)
    );
    """)
    
    # Insertar los lotes iniciales de La Arianita
    lotes_iniciales = [
        ('Lote Cacao',),
        ('Lote Palma Africana',),
        ('Lote Plátano',),
        ('Lote Cultivos Mixtos',),
        ('Lote Vacas Lecheras',),
        ('Lote Pollos de Corral',),
        ('GASTOS GENERALES',), # Un "lote" especial para gastos no asignados
    ]
    cursor.executemany("INSERT INTO lotes (nombre) VALUES (?)", lotes_iniciales)
    
    db.commit()
    db.close()
    print("Base de datos y tablas creadas con éxito.")

# --- Rutas de la Aplicación (El Cerebro) ---

@app.route('/')
def index():
    """Página principal: El Reporte de Costos."""
    db = get_db()
    
    gasto_general_lote = db.execute("SELECT id FROM lotes WHERE nombre = 'GASTOS GENERALES'").fetchone()
    gasto_general_lote_id = gasto_general_lote['id'] if gasto_general_lote else -1

    # 1. Total de Gastos Generales
    total_generales_row = db.execute(
        "SELECT SUM(monto) AS total FROM gastos WHERE lote_id = ?", (gasto_general_lote_id,)
    ).fetchone()
    total_generales = total_generales_row['total'] or 0.0
    
    # 2. Lotes de producción (excluyendo gastos generales)
    lotes = db.execute("SELECT * FROM lotes WHERE id != ?", (gasto_general_lote_id,)).fetchall()
    
    reporte = []
    for lote in lotes:
        gastos_row = db.execute(
            "SELECT SUM(monto) AS total FROM gastos WHERE lote_id = ?", (lote['id'],)
        ).fetchone()
        total_gastos = gastos_row['total'] or 0.0
        
        produccion_row = db.execute(
            "SELECT SUM(cantidad) AS total, unidad FROM produccion WHERE lote_id = ? GROUP BY unidad", 
            (lote['id'],)
        ).fetchone()
        
        total_produccion = 0.0
        unidad = "N/A"
        if produccion_row:
            total_produccion = produccion_row['total'] or 0.0
            unidad = produccion_row['unidad'] or "N/A"
            
        costo_unitario = 0.0
        if total_produccion > 0:
            costo_unitario = total_gastos / total_produccion
            
        reporte.append({
            "lote": lote['nombre'],
            "total_produccion": total_produccion,
            "unidad": unidad,
            "total_gastos": total_gastos,
            "costo_unitario": costo_unitario
        })

    db.close()
    # Ahora llamamos al archivo 'home.html'
    return render_template('home.html', reporte=reporte, gastos_generales=total_generales)

@app.route('/registrar_gasto', methods=['GET', 'POST'])
def registrar_gasto():
    db = get_db()
    
    if request.method == 'POST':
        fecha = request.form['fecha']
        monto = request.form['monto']
        categoria = request.form['categoria']
        lote_id = request.form['lote_id']
        descripcion = request.form['descripcion']
        
        db.execute(
            "INSERT INTO gastos (fecha, monto, categoria, lote_id, descripcion) VALUES (?, ?, ?, ?, ?)",
            (fecha, monto, categoria, lote_id, descripcion)
        )
        db.commit()
        db.close()
        return redirect(url_for('index'))
        
    lotes = db.execute("SELECT * FROM lotes ORDER BY nombre").fetchall()
    db.close()
    # Llamamos al archivo 'form_gasto.html'
    return render_template('form_gasto.html', lotes=lotes)

@app.route('/registrar_produccion', methods=['GET', 'POST'])
def registrar_produccion():
    db = get_db()
    
    if request.method == 'POST':
        fecha = request.form['fecha']
        lote_id = request.form['lote_id']
        cantidad = request.form['cantidad']
        unidad = request.form['unidad']
        
        db.execute(
            "INSERT INTO produccion (fecha, lote_id, cantidad, unidad) VALUES (?, ?, ?, ?)",
            (fecha, lote_id, cantidad, unidad)
        )
        db.commit()
        db.close()
        return redirect(url_for('index'))

    lotes = db.execute("SELECT * FROM lotes WHERE nombre != 'GASTOS GENERALES' ORDER BY nombre").fetchall()
    db.close()
    # Llamamos al archivo 'form_prod.html'
    return render_template('form_prod.html', lotes=lotes)

@app.route('/lotes', methods=['GET', 'POST'])
def gestionar_lotes():
    db = get_db()
    if request.method == 'POST':
        nombre_lote = request.form['nombre_lote']
        if nombre_lote:
            try:
                db.execute("INSERT INTO lotes (nombre) VALUES (?)", (nombre_lote,))
                db.commit()
            except sqlite3.IntegrityError:
                pass # El lote ya existe
        return redirect(url_for('gestionar_lotes'))
        
    lotes = db.execute("SELECT * FROM lotes ORDER BY id").fetchall()
    db.close()
    # Llamamos al archivo 'lotes.html'
    return render_template('lotes.html', lotes=lotes)

# --- Ejecutar la Aplicación ---

if __name__ == '__main__':
    print("Iniciando la aplicación de gestión...")
    init_db()  # Asegura que la base de datos esté creada
    print("Aplicación lista. Ábrela en tu navegador en:")
    print("http://12_7.0.0.1:5000") # (Evita el link directo)
    app.run(debug=True, host='127.0.0.1', port=5000)