from flask import Blueprint

auth = Blueprint('auth', __name__)
main = Blueprint('main', __name__)
inventory = Blueprint('inventory', __name__)
budget = Blueprint('budget', __name__)
audit = Blueprint('audit', __name__)
maintenance = Blueprint('maintenance', __name__)
notification = Blueprint('notification', __name__)
