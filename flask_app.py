from flask import Flask, render_template, request, jsonify, send_from_directory
import sqlite3
from datetime import datetime
import os
from pathlib import Path

app = Flask(__name__)

# Configuración: siempre lee HighscoreDB.sqlite ubicado junto a este archivo
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = str(BASE_DIR / 'HighscoreDB.sqlite')

def get_db_connection():
    """Conectar a la base de datos"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Permite acceder a columnas por nombre
    return conn

def timestamp_to_datetime(timestamp):
    """Convertir timestamp de Vocaluxe a fecha legible"""
    # Los timestamps de Vocaluxe parecen ser ticks de .NET
    # Convertimos dividiendo por 10,000,000 (ticks por segundo)
    try:
        if timestamp:
            # Convertir ticks .NET a segundos Unix
            unix_time = (timestamp - 621355968000000000) / 10000000
            dt = datetime.fromtimestamp(unix_time)
            return dt.strftime('%Y-%m-%d %H:%M:%S')
    except:
        return "Fecha desconocida"
    return "Fecha desconocida"

@app.route('/')
def index():
    """Página principal"""
    return render_template('index.html')

@app.route('/api/songs')
def get_songs():
    """API para obtener canciones con filtros"""
    conn = get_db_connection()
    
    # Parámetros de filtro
    search = request.args.get('search', '').strip()
    sort_by = request.args.get('sort_by', 'Title')
    sort_order = request.args.get('sort_order', 'ASC')
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    
    # Validar parámetros de ordenamiento
    valid_sort_columns = ['Artist', 'Title', 'NumPlayed', 'DateAdded']
    if sort_by not in valid_sort_columns:
        sort_by = 'Title'
    
    if sort_order not in ['ASC', 'DESC']:
        sort_order = 'ASC'
    
    where_clause = ""
    params = []
    
    if search:
        where_clause = " WHERE s.Artist LIKE ? OR s.Title LIKE ?"
        search_term = f"%{search}%"
        params = [search_term, search_term]
    
    # Obtener total de canciones
    cursor = conn.cursor()
    count_query = f"SELECT COUNT(*) FROM Songs s {where_clause}"
    cursor.execute(count_query, params)
    total = cursor.fetchone()[0]
    
    # Mapear ordenamiento
    order_mapping = {
        'Artist': 's.Artist',
        'Title': 's.Title',
        'NumPlayed': 'NumPlayed',
        'DateAdded': 's.DateAdded'
    }
    order_col = order_mapping[sort_by]
    
    # Cuenta puntajes en Scores coincidiendo por SongID o por Artista+Título normalizados
    query = f"""
        SELECT 
            s.id,
            s.Artist,
            s.Title,
            (
                SELECT COUNT(*)
                FROM Scores sc
                LEFT JOIN Songs s2 ON sc.SongID = s2.id
                WHERE sc.SongID = s.id
                   OR (
                       LOWER(TRIM(COALESCE(s2.Artist, ''))) = LOWER(TRIM(COALESCE(s.Artist, '')))
                       AND LOWER(TRIM(COALESCE(s2.Title, ''))) = LOWER(TRIM(COALESCE(s.Title, '')))
                   )
            ) AS NumPlayed,
            s.DateAdded
        FROM Songs s
        {where_clause}
        ORDER BY {order_col} {sort_order}
        LIMIT ? OFFSET ?
    """
    offset = (page - 1) * per_page
    params.extend([per_page, offset])
    
    cursor.execute(query, params)
    songs = cursor.fetchall()
    
    # Formatear resultados
    result = []
    for song in songs:
        result.append({
            'id': song['id'],
            'artist': song['Artist'],
            'title': song['Title'],
            'num_played': song['NumPlayed'],
            'date_added': timestamp_to_datetime(song['DateAdded'])
        })
    
    conn.close()
    
    return jsonify({
        'songs': result,
        'total': total,
        'page': page,
        'per_page': per_page,
        'total_pages': (total + per_page - 1) // per_page,
        'sort_by': sort_by,
        'sort_order': sort_order
    })

@app.route('/api/scores')
def get_scores():
    """API para obtener puntajes con filtros avanzados"""
    conn = get_db_connection()
    
    # Parámetros de filtro
    player = request.args.get('player', '').strip()
    song = request.args.get('song', '').strip()
    difficulty = request.args.get('difficulty', '').strip()
    mode = request.args.get('mode', '').strip()
    sort_by = request.args.get('sort_by', 'Date')
    sort_order = request.args.get('sort_order', 'DESC')
    search = request.args.get('search', '').strip()
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    
    # Validar parámetros de ordenamiento
    valid_sort_columns = ['PlayerName', 'Title', 'Artist', 'Score', 'Difficulty', 'Date']
    if sort_by not in valid_sort_columns:
        sort_by = 'Date'
    
    if sort_order not in ['ASC', 'DESC']:
        sort_order = 'DESC'
    
    # Construir consulta con JOIN
    query = """
        SELECT 
            Scores.*,
            Songs.Artist,
            Songs.Title,
            Songs.NumPlayed
        FROM Scores
        LEFT JOIN Songs ON Scores.SongID = Songs.id
        WHERE 1=1
    """
    
    count_query = """
        SELECT COUNT(*)
        FROM Scores
        LEFT JOIN Songs ON Scores.SongID = Songs.id
        WHERE 1=1
    """
    
    params = []
    count_params = []
    
    # Aplicar filtros
    if player:
        query += " AND Scores.PlayerName LIKE ?"
        count_query += " AND Scores.PlayerName LIKE ?"
        player_term = f"%{player}%"
        params.append(player_term)
        count_params.append(player_term)
    
    if song:
        query += " AND (Songs.Title LIKE ? OR Songs.Artist LIKE ?)"
        count_query += " AND (Songs.Title LIKE ? OR Songs.Artist LIKE ?)"
        song_term = f"%{song}%"
        params.append(song_term)
        params.append(song_term)
        count_params.append(song_term)
        count_params.append(song_term)
    
    if difficulty and difficulty != 'all':
        query += " AND Scores.Difficulty = ?"
        count_query += " AND Scores.Difficulty = ?"
        params.append(int(difficulty))
        count_params.append(int(difficulty))
    
    # Filtro por modo
    if mode and mode != 'all':
        if mode == 'normal':
            query += " AND Scores.Medley = 0 AND Scores.Duet = 0 AND Scores.ShortSong = 0"
            count_query += " AND Scores.Medley = 0 AND Scores.Duet = 0 AND Scores.ShortSong = 0"
        elif mode == 'medley':
            query += " AND Scores.Medley = 1"
            count_query += " AND Scores.Medley = 1"
        elif mode == 'duet':
            query += " AND Scores.Duet = 1"
            count_query += " AND Scores.Duet = 1"
        elif mode == 'short':
            query += " AND Scores.ShortSong = 1"
            count_query += " AND Scores.ShortSong = 1"
    
    if search:
        query += " AND (Scores.PlayerName LIKE ? OR Songs.Title LIKE ? OR Songs.Artist LIKE ?)"
        count_query += " AND (Scores.PlayerName LIKE ? OR Songs.Title LIKE ? OR Songs.Artist LIKE ?)"
        search_term = f"%{search}%"
        params.extend([search_term, search_term, search_term])
        count_params.extend([search_term, search_term, search_term])
    
    # Obtener total
    cursor = conn.cursor()
    cursor.execute(count_query, count_params)
    total = cursor.fetchone()[0]
    
    # Mapear columnas de ordenamiento
    column_mapping = {
        'PlayerName': 'Scores.PlayerName',
        'Title': 'Songs.Title',
        'Artist': 'Songs.Artist',
        'Score': 'Scores.Score',
        'Difficulty': 'Scores.Difficulty',
        'Date': 'Scores.Date'
    }
    
    # Ordenar y paginar
    order_column = column_mapping.get(sort_by, 'Scores.Score')
    query += f" ORDER BY {order_column} {sort_order}, Scores.Score DESC LIMIT ? OFFSET ?"
    offset = (page - 1) * per_page
    params.extend([per_page, offset])
    
    cursor.execute(query, params)
    scores = cursor.fetchall()
    
    # Mapear dificultad a texto
    difficulty_map = {
        0: "Fácil",
        1: "Medio", 
        2: "Difícil"
    }
    
    # Función para obtener texto del modo
    def get_mode_text(medley, duet, short_song):
        modes = []
        if medley:
            modes.append("Medley")
        if duet:
            modes.append("Dúo")
        if short_song:
            modes.append("Corta")
        if not modes:
            modes.append("Normal")
        return " + ".join(modes)
    
    # Formatear resultados
    result = []
    for score in scores:
        mode_text = get_mode_text(score['Medley'], score['Duet'], score['ShortSong'])
        
        result.append({
            'id': score['id'],
            'song_id': score['SongID'],
            'player': score['PlayerName'],
            'score': score['Score'],
            'artist': score['Artist'],
            'title': score['Title'],
            'difficulty': score['Difficulty'],
            'difficulty_text': difficulty_map.get(score['Difficulty'], f"Nivel {score['Difficulty']}"),
            'date': timestamp_to_datetime(score['Date']),
            'line_nr': score['LineNr'],
            'medley': bool(score['Medley']),
            'duet': bool(score['Duet']),
            'short_song': bool(score['ShortSong']),
            'mode_text': mode_text
        })
    
    conn.close()
    
    return jsonify({
        'scores': result,
        'total': total,
        'page': page,
        'per_page': per_page,
        'total_pages': (total + per_page - 1) // per_page,
        'sort_by': sort_by,
        'sort_order': sort_order
    })

@app.route('/api/stats')
def get_stats():
    """API para obtener estadísticas generales"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Estadísticas básicas
    cursor.execute("SELECT COUNT(*) FROM Songs")
    total_songs = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM Scores")
    total_scores = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(DISTINCT PlayerName) FROM Scores")
    total_players = cursor.fetchone()[0]
    
    cursor.execute("SELECT PlayerName, COUNT(*) as plays FROM Scores GROUP BY PlayerName ORDER BY plays DESC LIMIT 10")
    top_players = cursor.fetchall()
    
    cursor.execute("SELECT Songs.Artist, Songs.Title, COUNT(*) as plays FROM Scores JOIN Songs ON Scores.SongID = Songs.id GROUP BY SongID ORDER BY plays DESC LIMIT 10")
    top_songs = cursor.fetchall()
    
    cursor.execute("SELECT PlayerName, MAX(Score) as max_score FROM Scores GROUP BY PlayerName ORDER BY max_score DESC LIMIT 10")
    top_scores = cursor.fetchall()
    
    conn.close()
    
    return jsonify({
        'total_songs': total_songs,
        'total_scores': total_scores,
        'total_players': total_players,
        'top_players': [{'player': p['PlayerName'], 'plays': p['plays']} for p in top_players],
        'top_songs': [{'artist': s['Artist'], 'title': s['Title'], 'plays': s['plays']} for s in top_songs],
        'top_scores': [{'player': s['PlayerName'], 'score': s['max_score']} for s in top_scores]
    })

@app.route('/api/players')
def get_players():
    """API para obtener lista de jugadores"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT DISTINCT PlayerName FROM Scores ORDER BY PlayerName")
    players = [row['PlayerName'] for row in cursor.fetchall()]
    
    conn.close()
    
    return jsonify({'players': players})

@app.route('/api/mode-stats')
def get_mode_stats():
    """API para obtener estadísticas por modo de juego"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Obtener estadísticas por modo
    cursor.execute("""
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN Medley = 1 AND Duet = 0 AND ShortSong = 0 THEN 1 ELSE 0 END) as medley_only,
            SUM(CASE WHEN Duet = 1 AND Medley = 0 AND ShortSong = 0 THEN 1 ELSE 0 END) as duet_only,
            SUM(CASE WHEN ShortSong = 1 AND Medley = 0 AND Duet = 0 THEN 1 ELSE 0 END) as short_only,
            SUM(CASE WHEN Medley = 1 AND Duet = 1 THEN 1 ELSE 0 END) as medley_duet,
            SUM(CASE WHEN Medley = 0 AND Duet = 0 AND ShortSong = 0 THEN 1 ELSE 0 END) as normal
        FROM Scores
    """)
    
    stats = cursor.fetchone()
    conn.close()
    
    return jsonify({
        'total': stats['total'],
        'modes': {
            'normal': stats['normal'],
            'medley': stats['medley_only'],
            'duet': stats['duet_only'],
            'short': stats['short_only'],
            'medley_duet': stats['medley_duet']
        }
    })

@app.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(app.root_path, 'static'),
                               'favicon.ico', mimetype='image/vnd.microsoft.icon')

if __name__ == '__main__':
    # Verificar que la base de datos existe
    if not Path(DB_PATH).exists():
        print(f"Error: No se encuentra el archivo {DB_PATH}")
        print("Coloca el archivo HighscoreDB.sqlite en la misma carpeta que flask_app.py")
    else:
        app.run(debug=True, host='0.0.0.0', port=5000)