import os
from flask import Flask
from extensions import db, login_manager, bcrypt, csrf
from routes import init_routes

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = 'dev-secret-key-change-in-prod'
    
    # Store db in the db/ directory if we want, or just in instance folder
    db_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'db', 'patient_monitor.db')
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'

    db.init_app(app)
    login_manager.init_app(app)
    bcrypt.init_app(app)
    csrf.init_app(app)
    
    login_manager.login_view = 'login'
    login_manager.login_message_category = 'info'

    init_routes(app)

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True)
