def add_widget_cors_headers(headers, path, url):
    if url.startswith("/static/widgets/"):
        headers["Access-Control-Allow-Origin"] = "*"
