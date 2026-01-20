#!/usr/keio/Anaconda3-2024.10-1/bin/python

# --- ライブラリのインポート ---
import sqlite3
from typing import Final, Optional

# Flask関連の主要な部品をインポートします。
# Flask: Webアプリケーション本体を作るためのクラス。
# g: リクエストごとにデータを一時的に保存できる特殊なオブジェクト。
# render_template: HTMLファイル（テンプレート）を読み込んで、動的なページを生成する関数。
# request: ユーザーからのリクエスト情報（URLのパラメータなど）が入っているオブジェクト。
from flask import Flask, g, render_template, request

# --- 定数の定義 ---
# データベースファイルの名前を定数として定義しておきます。
# こうすることで、後からファイル名を変更したい場合に、この一行を修正するだけで済みます。
DATABASE: Final[str] = 'database.db'

# --- Flaskアプリケーションの準備 ---
# Flaskクラスのインスタンス（実体）を作成します。
# `__name__` はPythonが自動的に設定する特別な変数で、
# このファイルが直接実行された場合は "__main__" に、
# 他からインポートされた場合はモジュール名になります。
# Flaskはこれを見て、アプリケーションのルートパスを決定します。
app = Flask(__name__)


# --- データベース関連の関数 ---

def get_db() -> sqlite3.Connection:
    """
    データベース接続を取得する関数。

    この関数は、同一リクエスト中では常に同じデータベース接続を返します。
    - 最初の呼び出しでデータベースに接続し、その接続を `g` オブジェクトに保存します。
    - 2回目以降の呼び出しでは、`g` に保存された接続を使い回します。
    これにより、リクエスト処理中に何度もデータベース接続・切断を繰り返す無駄を防ぎます。
    """
    # `g` オブジェクトに `_database` という名前で接続情報が保存されているか確認
    db = getattr(g, '_database', None)

    # 接続情報がなければ、新たに接続を作成する
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        # 外部キー制約を有効にする（データの整合性を保つために重要）
        db.execute('PRAGMA foreign_keys = ON')
        # 取得したデータを辞書のようにカラム名でアクセスできるようにする
        # これがないと、`row[0]` のようにインデックスでしかアクセスできない
        db.row_factory = sqlite3.Row
    return db


@app.teardown_appcontext
def close_connection(exception: Optional[BaseException]) -> None:
    """
    リクエスト終了時にデータベース接続を自動的に閉じる関数。

    `@app.teardown_appcontext` デコレータを付けておくことで、
    Flaskはリクエストの処理が終わった後（成功時もエラー時も）に、
    自動的にこの関数を呼び出してくれます。
    これにより、データベース接続の閉じ忘れを防ぎます。
    """
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()


# --- ルーティングとビュー関数 ---
# ここから下が、各URLにアクセスされたときに実行される処理（ビュー関数）です。
# `@app.route(...)` の部分を「デコレータ」と呼び、関数の直前に置くことで
# その関数に特定の機能（この場合はURLとの関連付け）を追加します。

@app.route('/')
def index() -> str:
    """
    トップページ (`/`) にアクセスされたときに呼ばれる関数。
    """
    # get_db() を使ってデータベース接続を取得し、SQLを実行するための「カーソル」を作成
    cur = get_db().cursor()

    # --- データベースからデータを取得するSQLクエリ ---
    # 高評価作品を5件取得
    recommendations = cur.execute('''
        SELECT a.id, a.title, a.rating, c.name as company_name
        FROM anime a
        JOIN companies c ON a.company_id = c.id
        ORDER BY a.rating DESC
        LIMIT 5
    ''').fetchall()

    # 全てのジャンル名を取得（重複なし）
    genres = cur.execute('''
        SELECT id, name FROM genres GROUP BY name ORDER BY name
    ''').fetchall()

    # 全ての原作種別を取得（重複なし）
    original_types = cur.execute('''
        SELECT DISTINCT type FROM originals ORDER BY type
    ''').fetchall()

    # 全ての放送媒体を取得
    broadcast_media = cur.execute('''
        SELECT id, name FROM broadcast_media ORDER BY name
    ''').fetchall()

    # --- HTMLを生成して返す ---
    # `render_template` を使って、`templates/index.html` ファイルを読み込みます。
    # その際に、第二引数以降で指定した変数（`recommendations`など）をHTMLファイルに渡し、
    # 動的なWebページを生成してユーザーのブラウザに返します。
    return render_template('index.html',
                           recommendations=recommendations,
                           genres=genres,
                           original_types=original_types,
                           broadcast_media=broadcast_media)


@app.route('/search')
def search() -> str:
    """
    検索ページ (`/search?keyword=...`) にアクセスされたときに呼ばれる関数。
    """
    cur = get_db().cursor()

    # --- URLのクエリパラメータを取得 ---
    # `request.args.get('keyword', '')` は、URLの `?` 以降の部分
    # (例: /search?keyword=冒険) から 'keyword' の値を取得します。
    # もし 'keyword' が無ければ、デフォルト値として空文字列 `''` を使います。
    keyword = request.args.get('keyword', '')

    if keyword:
        # 検索キーワードで部分一致するアニメを検索
        search_pattern = f'%{keyword}%'
        anime_list = cur.execute('''
            SELECT a.id, a.title, a.rating, c.name as company_name
            FROM anime a
            JOIN companies c ON a.company_id = c.id
            WHERE a.title LIKE ?
            ORDER BY a.rating DESC
        ''', (search_pattern, )).fetchall()
    else:
        anime_list = []

    # `search-results.html` に検索キーワードと結果を渡して表示
    return render_template('search-results.html',
                           keyword=keyword,
                           anime_list=anime_list)


@app.route('/anime/<int:id>')
def anime_detail(id: int) -> str:
    """
    アニメ詳細ページ (`/anime/1` など) にアクセスされたときに呼ばれる関数。

    URLの一部を引数として受け取ることができます。
    `<int:id>` の部分は、URLのこの部分が整数(`int`)であり、
    `id` という名前の引数として関数に渡されることを示します。
    """
    cur = get_db().cursor()

    # 指定されたIDのアニメ情報を取得
    anime = cur.execute('''
        SELECT a.id, a.title, a.synopsis, a.rating, a.theme_song,
               c.name as company_name,
               o.type as original_type, o.author as original_author, o.start_year as original_start_year,
               ar.id as artist_id, ar.name as artist_name
        FROM anime a
        JOIN companies c ON a.company_id = c.id
        JOIN originals o ON a.original_id = o.id
        JOIN artists ar ON a.artist_id = ar.id
        WHERE a.id = ?
    ''', (id,)).fetchone()

    # もし指定されたIDのアニメが見つからなければ、専用のページを表示
    if anime is None:
        return render_template('anime-not-found.html')

    # 関連情報を追加で取得
    genres = cur.execute('SELECT id, name FROM genres WHERE anime_id = ?', (id,)).fetchall()

    members = []
    if anime['artist_id']:
        members = cur.execute('SELECT name FROM artists WHERE member_id = ?', (anime['artist_id'],)).fetchall()

    broadcast_media = cur.execute('''
        SELECT bm.name, bm.fee
        FROM broadcast_media bm
        JOIN anime_broadcast_media abm ON bm.id = abm.broadcast_media_id
        WHERE abm.anime_id = ?
    ''', (id,)).fetchall()

    return render_template('anime-detail.html',
                           anime=anime,
                           genres=genres,
                           members=members,
                           broadcast_media=broadcast_media)


@app.route('/genre/<int:id>')
def genre_list(id: int) -> str:
    """
    ジャンル別リストページ (`/genre/1` など) にアクセスされたときに呼ばれる関数。
    """
    cur = get_db().cursor()

    genre = cur.execute('SELECT name FROM genres WHERE id = ?', (id,)).fetchone()
    if genre is None:
        return render_template('genre-not-found.html')

    genre_name = genre['name']

    # 指定されたジャンルに属するアニメのリストを取得
    anime_list = cur.execute('''
        SELECT a.id, a.title, a.rating, c.name as company_name,
               /* GROUP_CONCATは、グループ化された複数の行の値を連結して一つの文字列にする集計関数 */
               /* ここでは、同じアニメIDに紐づく放送媒体名をカンマ区切りで連結している */
               GROUP_CONCAT(DISTINCT bm.name) as broadcast_media_names
        FROM anime a
        JOIN companies c ON a.company_id = c.id
        JOIN genres g ON a.id = g.anime_id
        JOIN anime_broadcast_media abm ON a.id = abm.anime_id
        JOIN broadcast_media bm ON abm.broadcast_media_id = bm.id
        WHERE g.name = ?
        /* anime.id でグループ化することで、アニメごとに集計を行う */
        GROUP BY a.id
        ORDER BY a.rating DESC
    ''', (genre_name,)).fetchall()

    return render_template('genre-list.html',
                           genre_name=genre_name,
                           anime_list=anime_list)


@app.route('/original-type/<type>')
def original_type_list(type: str) -> str:
    """
    原作種別リストページ (`/original-type/漫画` など) にアクセスされたときに呼ばれる関数。
    `<type>` のように型を指定しない場合、URLの一部は文字列として扱われます。
    """
    cur = get_db().cursor()

    results = cur.execute('''
        SELECT o.author, o.start_year, a.id as anime_id, a.title as anime_title
        FROM originals o
        JOIN anime a ON a.original_id = o.id
        WHERE o.type = ?
        ORDER BY o.start_year DESC
    ''', (type,)).fetchall()

    return render_template('original-type-list.html',
                           original_type=type,
                           results=results)


@app.route('/artist/<int:id>')
def artist_list(id: int) -> str:
    """
    アーティスト詳細ページ (`/artist/1` など) にアクセスされたときに呼ばれる関数。
    """
    cur = get_db().cursor()

    artist = cur.execute('SELECT id, name FROM artists WHERE id = ?', (id,)).fetchone()
    if artist is None:
        return render_template('artist-not-found.html')

    songs = cur.execute('''
        SELECT a.theme_song, a.id as anime_id, a.title as anime_title
        FROM anime a
        WHERE a.artist_id = ?
        ORDER BY a.title
    ''', (id,)).fetchall()

    members = cur.execute('SELECT id, name FROM artists WHERE member_id = ?', (id,)).fetchall()
    parent_artist = cur.execute('''
        SELECT a2.id, a2.name
        FROM artists a1
        JOIN artists a2 ON a1.member_id = a2.id
        WHERE a1.id = ?
    ''', (id,)).fetchone()

    return render_template('artist-list.html',
                           artist=artist,
                           songs=songs,
                           members=members,
                           parent_artist=parent_artist)


@app.route('/artist/search')
def artist_search() -> str:
    """
    アーティスト検索ページ (`/artist/search`) にアクセスされたときに呼ばれる関数。
    """
    cur = get_db().cursor()
    keyword = request.args.get('keyword', '')

    if keyword:
        search_pattern = f'%{keyword}%'
        artists = cur.execute('SELECT id, name FROM artists WHERE name LIKE ? ORDER BY name', (search_pattern,)).fetchall()
    else:
        # キーワードがなければ全件検索
        artists = cur.execute('SELECT id, name FROM artists ORDER BY name').fetchall()

    return render_template('artist-search.html', keyword=keyword, artists=artists)


@app.route('/broadcast-media')
def broadcast_media_list() -> str:
    """
    放送媒体一覧ページ (`/broadcast-media`) にアクセスされたときに呼ばれる関数。
    """
    cur = get_db().cursor()

    media_list = cur.execute('''
        SELECT bm.id, bm.name, bm.fee,
               COUNT(abm.anime_id) as anime_count
        FROM broadcast_media bm
        LEFT JOIN anime_broadcast_media abm ON bm.id = abm.broadcast_media_id
        GROUP BY bm.id
        ORDER BY bm.name
    ''').fetchall()

    return render_template('broadcast-media-list.html',
                           media_list=media_list)


@app.route('/broadcast-media/<int:id>')
def broadcast_media_detail(id: int) -> str:
    """
    放送媒体ごとの作品一覧ページ (`/broadcast-media/1` など) にアクセスされたときに呼ばれる関数。
    """
    cur = get_db().cursor()

    media = cur.execute('SELECT id, name, fee FROM broadcast_media WHERE id = ?', (id,)).fetchone()
    if media is None:
        return render_template('broadcast-media-not-found.html')

    anime_list = cur.execute('''
        SELECT a.id, a.title, a.rating
        FROM anime a
        JOIN anime_broadcast_media abm ON a.id = abm.anime_id
        WHERE abm.broadcast_media_id = ?
        ORDER BY a.rating DESC
    ''', (id,)).fetchall()

    return render_template('broadcast-media-detail.html',
                           media=media,
                           anime_list=anime_list)


# --- Pythonスクリプトとして直接実行された場合の処理 ---
if __name__ == '__main__':
    # `python app.py` のようにこのファイルが直接実行された場合、
    # Flaskに組み込まれている開発用サーバーを起動します。
    # `debug=True` に設定すると、コードを保存するたびにサーバーが自動で再起動（ホットリロード）したり、
    # エラーが発生したときにブラウザ上で詳しい原因を確認できるデバッグ画面が表示されたりして、開発が便利になります。
    app.run(debug=True, host='0.0.0.0', port=5000)