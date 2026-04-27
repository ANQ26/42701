from app import create_app, db
from app.models import User, Department, Item, ItemCategory, Inventory, PurchaseRequest, PurchaseOrder, \
    Requisition, Return, Transfer, WriteOff, Budget, Audit, Maintenance, Notification

app = create_app()


@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Department': Department,
        'Item': Item,
        'ItemCategory': ItemCategory,
        'Inventory': Inventory,
        'PurchaseRequest': PurchaseRequest,
        'PurchaseOrder': PurchaseOrder,
        'Requisition': Requisition,
        'Return': Return,
        'Transfer': Transfer,
        'WriteOff': WriteOff,
        'Budget': Budget,
        'Audit': Audit,
        'Maintenance': Maintenance,
        'Notification': Notification
    }


@app.cli.command()
def init_db():
    db.create_all()
    print('数据库初始化完成。')
