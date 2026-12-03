import sqlite3
import sys
from pathlib import Path

def explore_vocaluxe_db(db_path):
    """
    Explora la estructura de la base de datos de Vocaluxe
    """
    try:
        # Verificar si el archivo existe
        if not Path(db_path).exists():
            print(f"Error: El archivo '{db_path}' no existe.")
            return
        
        # Conectar a la base de datos
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print("=" * 60)
        print("EXPLORADOR DE BASE DE DATOS VOCALUXE")
        print("=" * 60)
        
        # 1. Obtener información general
        print("\n1. INFORMACIÓN GENERAL:")
        print("-" * 40)
        
        # Obtener versión de SQLite
        cursor.execute("SELECT sqlite_version();")
        sqlite_version = cursor.fetchone()[0]
        print(f"Versión de SQLite: {sqlite_version}")
        
        # Obtener todas las tablas
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        
        print(f"\n2. TABLAS ENCONTRADAS ({len(tables)}):")
        print("-" * 40)
        
        for i, (table_name,) in enumerate(tables, 1):
            print(f"{i}. {table_name}")
        
        # 3. Explorar estructura de cada tabla
        print("\n3. ESTRUCTURA DETALLADA DE CADA TABLA:")
        print("-" * 40)
        
        for table_name, in tables:
            print(f"\n📊 TABLA: {table_name}")
            print("-" * 30)
            
            # Obtener estructura de la tabla
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = cursor.fetchall()
            
            print("Columnas:")
            for col in columns:
                col_id, col_name, col_type, not_null, default_val, pk = col
                constraints = []
                if not_null:
                    constraints.append("NOT NULL")
                if pk:
                    constraints.append("PRIMARY KEY")
                if default_val is not None:
                    constraints.append(f"DEFAULT {default_val}")
                
                constraints_str = " ".join(constraints)
                print(f"  - {col_name}: {col_type} {constraints_str}")
            
            # Obtener índices
            cursor.execute(f"PRAGMA index_list({table_name})")
            indexes = cursor.fetchall()
            
            if indexes:
                print("\nÍndices:")
                for idx in indexes:
                    idx_seq, idx_name, unique = idx
                    unique_str = "UNIQUE" if unique else ""
                    print(f"  - {idx_name} {unique_str}")
                    
                    # Obtener columnas del índice
                    cursor.execute(f"PRAGMA index_info({idx_name})")
                    idx_cols = cursor.fetchall()
                    idx_col_names = [col[2] for col in idx_cols]
                    print(f"    Columnas: {', '.join(idx_col_names)}")
            
            # Mostrar cantidad de registros
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = cursor.fetchone()[0]
            print(f"\nRegistros: {count}")
            
            # Mostrar algunos datos de ejemplo (si hay registros)
            if count > 0:
                cursor.execute(f"SELECT * FROM {table_name} LIMIT 3")
                sample_rows = cursor.fetchall()
                
                print("Ejemplos de datos (primeras 3 filas):")
                for row in sample_rows:
                    # Limitar la longitud de cada campo para mejor visualización
                    truncated_row = []
                    for field in row:
                        if field is None:
                            truncated_row.append("NULL")
                        elif isinstance(field, str) and len(field) > 50:
                            truncated_row.append(f"'{field[:50]}...'")
                        elif isinstance(field, (int, float)):
                            truncated_row.append(str(field))
                        else:
                            truncated_row.append(f"'{field}'")
                    
                    print(f"  {truncated_row}")
        
        # 4. Obtener relaciones (foreign keys)
        print("\n4. RELACIONES ENTRE TABLAS:")
        print("-" * 40)
        
        for table_name, in tables:
            cursor.execute(f"PRAGMA foreign_key_list({table_name})")
            foreign_keys = cursor.fetchall()
            
            if foreign_keys:
                print(f"\n🔗 Relaciones para la tabla '{table_name}':")
                for fk in foreign_keys:
                    id, seq, from_table, from_col, to_table, to_col, on_update, on_delete = fk
                    print(f"  {from_col} → {to_table}({to_col})")
                    print(f"    ON UPDATE: {on_update}, ON DELETE: {on_delete}")
        
        # 5. Exportar esquema SQL
        print("\n5. ESQUEMA COMPLETO SQL:")
        print("-" * 40)
        
        for table_name, in tables:
            cursor.execute(f"SELECT sql FROM sqlite_master WHERE type='table' AND name='{table_name}'")
            table_schema = cursor.fetchone()
            if table_schema and table_schema[0]:
                print(f"\n-- Tabla: {table_name}")
                print(table_schema[0])
        
        # Cerrar conexión
        conn.close()
        
        print("\n" + "=" * 60)
        print("EXPLORACIÓN COMPLETADA")
        print("=" * 60)
        
    except sqlite3.Error as e:
        print(f"\n❌ Error de SQLite: {e}")
    except Exception as e:
        print(f"\n❌ Error inesperado: {e}")

def export_schema_to_file(db_path, output_file="vocaluxe_schema.txt"):
    """
    Exporta el esquema completo a un archivo de texto
    """
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("=" * 60 + "\n")
            f.write("ESQUEMA DE BASE DE DATOS VOCALUXE\n")
            f.write("=" * 60 + "\n\n")
            
            # Tablas
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = cursor.fetchall()
            
            for table_name, in tables:
                f.write(f"\n📊 TABLA: {table_name}\n")
                f.write("-" * 40 + "\n")
                
                # Columnas
                cursor.execute(f"PRAGMA table_info({table_name})")
                columns = cursor.fetchall()
                
                for col in columns:
                    col_id, col_name, col_type, not_null, default_val, pk = col
                    f.write(f"  {col_name}: {col_type}")
                    if pk:
                        f.write(" (PRIMARY KEY)")
                    f.write("\n")
        
        conn.close()
        print(f"\n✅ Esquema exportado a: {output_file}")
        
    except Exception as e:
        print(f"❌ Error al exportar: {e}")

if __name__ == "__main__":
    # Verificar argumentos
    if len(sys.argv) < 2:
        print("Uso: python explorador_vocaluxe.py <ruta_del_archivo.sqlite> [exportar]")
        print("\nEjemplos:")
        print("  python explorador_vocaluxe.py HighscoreDB.sqlite")
        print("  python explorador_vocaluxe.py HighscoreDB.sqlite exportar")
        sys.exit(1)
    
    db_file = sys.argv[1]
    
    # Ejecutar exploración
    explore_vocaluxe_db(db_file)
    
    # Exportar si se solicita
    if len(sys.argv) > 2 and sys.argv[2].lower() == "exportar":
        export_schema_to_file(db_file)
