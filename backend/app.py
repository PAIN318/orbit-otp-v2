# backend/app.py
import os
from flask import Flask
from flask_cors import CORS
from .routes import api

app = Flask(__name__)
origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
CORS(app, origins=origins.split(","))
app.register_blueprint(api, url_prefix="/api")
