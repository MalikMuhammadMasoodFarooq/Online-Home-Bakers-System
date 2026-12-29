from flask import Flask, render_template, redirect, url_for, request, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from flask_migrate import Migrate

app = Flask(__name__)
app.secret_key = 'your_secret_key'  # Replace with a strong secret key
# Database configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///baker_shop.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)
migrate = Migrate(app, db)
# Initialize Login Manager
login_manager = LoginManager(app)
login_manager.login_view = 'login'


# Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(50), nullable=False)

    def check_password(self, password):
        return check_password_hash(self.password, password)

    def set_password(self, password):
        self.password = generate_password_hash(password)


class Cake(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    category = db.Column(db.String(100), nullable=False)
    size = db.Column(db.String(50), nullable=False)
    price = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(200))

    def __repr__(self):
        return f'<Cake {self.name}>'


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    cake_id = db.Column(db.Integer, db.ForeignKey('cake.id'), nullable=False)  # ForeignKey to Cake
    status = db.Column(db.String(50), default='Pending')
    quantity = db.Column(db.Integer, nullable=False, default=1)  # New field for quantity
    order_date = db.Column(db.DateTime, default=datetime.utcnow)
    total_price = db.Column(db.Float)
    customization = db.Column(db.String(200))  # Customization details
    payment_method = db.Column(db.String(50))  # 'credit_card' or 'cash_on_delivery'
    payment_status = db.Column(db.String(50), default='Pending')  # 'Completed' or 'Pending'

    customer = db.relationship('User', backref='orders')
    cake = db.relationship('Cake', backref='orders')  # Relationship to Cake model


class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    transaction_date = db.Column(db.DateTime, nullable=False)


class Cart(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    cake_id = db.Column(db.Integer, db.ForeignKey('cake.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    customization = db.Column(db.String(500))  # Customization details

    # Relationships
    user = db.relationship('User', backref='cart')
    cake = db.relationship('Cake', backref='cart_items')

    @property
    def total_price(self):
        """Calculate the total price for this cart item."""
        return self.cake.price * self.quantity


# User session management
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@app.route('/')
def index():
    categories = Cake.query.all()
    return render_template('index.html', categories=categories)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            login_user(user)
            flash('Login successful!', 'success')
            if user.role == 'Admin':
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('customer_dashboard'))
        flash('Invalid credentials, please try again.', 'danger')
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        role = request.form['role']

        # Hash the password before storing
        new_user = User(username=username, role=role)
        new_user.set_password(password)

        db.session.add(new_user)
        db.session.commit()
        flash('Registration successful!', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))


@app.route('/admin_dashboard')
@login_required
def admin_dashboard():
    if current_user.role != 'Admin':
        flash('Access denied!', 'danger')
        return redirect(url_for('index'))

    # Get total orders, excluding admin users
    total_orders = Order.query.count() or 0  # Set to 0 if None

    # Get total users excluding admin
    total_users = User.query.filter(User.role != 'Admin').count() or 0

    # Get total sales
    total_sales = db.session.query(db.func.sum(Order.total_price)).scalar() or 0

    # Get the number of pending orders
    pending_orders = Order.query.filter_by(status='Pending').count() or 0

    return render_template('admin_dashboard.html',
                           total_orders=total_orders,
                           total_users=total_users,
                           total_sales=total_sales,
                           pending_orders=pending_orders)


@app.route('/admin/cakes')
@login_required
def view_cakes():
    if current_user.role != 'Admin':
        flash('Access Denied!', 'danger')
        return redirect(url_for('index'))

    cakes = Cake.query.all()  # Fetch all cakes from the database
    return render_template('view_cakes.html', cakes=cakes)


@app.route('/admin/cakes/add', methods=['GET', 'POST'])
@login_required
def add_cake():
    if current_user.role != 'Admin':
        flash('Access Denied!', 'danger')
        return redirect(url_for('index'))

    if request.method == 'POST':
        name = request.form['name']
        category = request.form['category']
        size = request.form['size']
        price = request.form['price']
        description = request.form['description']

        # Add the new cake to the database
        new_cake = Cake(name=name, category=category, size=size, price=price, description=description)
        db.session.add(new_cake)
        db.session.commit()

        flash('Cake added successfully!', 'success')
        return redirect(url_for('view_cakes'))

    return render_template('add_cake.html')


@app.route('/admin/cakes/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_cake(id):
    if current_user.role != 'Admin':
        flash('Access Denied!', 'danger')
        return redirect(url_for('index'))

    cake = Cake.query.get_or_404(id)

    if request.method == 'POST':
        cake.name = request.form['name']
        cake.category = request.form['category']
        cake.size = request.form['size']
        cake.price = request.form['price']
        cake.description = request.form['description']
        db.session.commit()
        flash('Cake updated successfully!', 'success')
        return redirect(url_for('view_cakes'))

    return render_template('edit_cake.html', cake=cake)


@app.route('/admin/cakes/delete/<int:id>', methods=['POST'])
@login_required
def delete_cake(id):
    if current_user.role != 'Admin':
        flash('Access Denied!', 'danger')
        return redirect(url_for('index'))

    cake = Cake.query.get_or_404(id)
    db.session.delete(cake)
    db.session.commit()
    flash('Cake deleted successfully!', 'success')
    return redirect(url_for('view_cakes'))


@app.route('/admin/users')
@login_required
def view_users():
    if current_user.role != 'Admin':
        flash('Access Denied!', 'danger')
        return redirect(url_for('index'))

    users = User.query.all()  # Fetch all users
    return render_template('view_users.html', users=users)


@app.route('/admin/users/edit/<int:user_id>', methods=['GET', 'POST'])
@login_required
def edit_user(user_id):
    if current_user.role != 'Admin':
        flash('Access Denied!', 'danger')
        return redirect(url_for('index'))

    user = User.query.get_or_404(user_id)
    if request.method == 'POST':
        user.username = request.form['username']
        user.password = generate_password_hash(request.form['password'])  # Hash new password
        user.role = request.form['role']
        db.session.commit()
        flash('User details updated!', 'success')
        return redirect(url_for('view_users'))

    return render_template('edit_user.html', user=user)


@app.route('/admin/users/delete/<int:user_id>', methods=['POST'])
@login_required
def delete_user(user_id):
    if current_user.role != 'Admin':
        flash('Access Denied!', 'danger')
        return redirect(url_for('index'))

    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    flash('User deleted successfully!', 'success')
    return redirect(url_for('view_users'))


@app.route('/admin/orders')
@login_required
def orders_management():
    if current_user.role != 'Admin':
        flash('Access Denied!', 'danger')
        return redirect(url_for('index'))

    orders = Order.query.all()
    return render_template('orders_management.html', orders=orders)



@app.route('/admin/sales')
@login_required
def sales_records():
    if current_user.role != 'Admin':
        flash('Access Denied!', 'danger')
        return redirect(url_for('index'))

    sales = Order.query.filter_by(status='Completed').all()
    return render_template('sales_records.html', sales=sales)


@app.route('/admin/transactions')
@login_required
def view_transactions():
    if current_user.role != 'Admin':
        flash('Access Denied!', 'danger')
        return redirect(url_for('index'))

    # Fetch all transaction records
    transactions = Transaction.query.all()
    return render_template('view_transactions.html', transactions=transactions)


@app.route('/customer_dashboard')
@login_required
def customer_dashboard():
    if current_user.role != 'Customer':
        flash('Access denied!', 'danger')
        return redirect(url_for('index'))

    # Fetch user's orders
    orders = Order.query.filter_by(customer_id=current_user.id).all()

    return render_template('customer_dashboard.html', orders=orders)


@app.route('/customer/view_cakes')
@login_required
def customer_view_cakes():
    cakes = Cake.query.all()
    cart_items = Cart.query.filter_by(user_id=current_user.id).all()
    cart_quantities = {item.cake_id: item.quantity for item in cart_items}
    return render_template('customer_view_cakes.html', cakes=cakes, cart_quantities=cart_quantities)


@app.route('/cart', methods=['GET', 'POST'])
@login_required
def cart_management():
    if request.method == 'POST':
        cake_id = request.form['cake_id']
        quantity = int(request.form['quantity'])
        customization = request.form.get('customization', '').strip()  # Fetch customization details

        # Check if the item is already in the cart
        cart_item = Cart.query.filter_by(user_id=current_user.id, cake_id=cake_id, customization=customization).first()

        if cart_item:
            # Update the quantity if the item with the same customization exists
            cart_item.quantity += quantity
        else:
            # Add a new item to the cart
            new_cart_item = Cart(
                user_id=current_user.id,
                cake_id=cake_id,
                quantity=quantity,
                customization=customization
            )
            db.session.add(new_cart_item)

        db.session.commit()
        flash('Item added to cart', 'success')
        return redirect(url_for('cart_management'))

    # Fetch all items in the cart
    cart_items = Cart.query.filter_by(user_id=current_user.id).all()
    return render_template('cart.html', cart_items=cart_items)


@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    cart_items = Cart.query.filter_by(user_id=current_user.id).all()

    if not cart_items:
        flash('Your cart is empty!', 'danger')
        return redirect(url_for('customer_view_cakes'))

    total_price = sum(item.cake.price * item.quantity for item in cart_items)

    if request.method == 'POST':
        payment_method = request.form['payment_method']

        # Create an order for each cart item
        for item in cart_items:
            new_order = Order(
                customer_id=current_user.id,
                cake_id=item.cake.id,
                quantity=item.quantity,  # Transfer quantity from Cart to Order
                total_price=item.cake.price * item.quantity,
                payment_method=payment_method,
                payment_status='Pending',
                status='Pending'
            )
            db.session.add(new_order)

        db.session.commit()

        # Clear the cart after checkout
        Cart.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()

        flash('Your order has been placed successfully!', 'success')
        return redirect(url_for('view_orders'))

    return render_template('checkout.html', total_price=total_price, cart_items=cart_items)


@app.route('/view_orders')
@login_required
def view_orders():
    orders = Order.query.filter_by(customer_id=current_user.id).all()
    return render_template('view_orders.html', orders=orders)


@app.route('/update_order/<int:order_id>', methods=['GET', 'POST'])
@login_required
def update_order(order_id):
    order = Order.query.get_or_404(order_id)

    if request.method == 'POST':
        # Get updated data from the form
        order.quantity = int(request.form['quantity'])
        order.customization = request.form['customization']
        order.total_price = order.quantity * order.cake.price  # Update total price
        db.session.commit()

        flash('Order updated successfully!', 'success')
        return redirect(url_for('view_orders'))

    return render_template('update_order.html', order=order)


@app.route('/delete_order/<int:order_id>', methods=['POST'])
@login_required
def delete_order(order_id):
    order = Order.query.get_or_404(order_id)
    db.session.delete(order)
    db.session.commit()
    flash('Order deleted successfully!', 'success')
    return redirect(url_for('view_orders'))


@app.route('/update_cart/<int:cart_id>', methods=['POST'])
@login_required
def update_cart(cart_id):
    cart_item = Cart.query.get_or_404(cart_id)

    # Ensure the user owns the cart item
    if cart_item.user_id != current_user.id:
        flash('Unauthorized action!', 'danger')
        return redirect(url_for('cart_management'))

    # Get updated values from the form
    new_quantity = int(request.form['quantity'])
    new_customization = request.form.get('customization', '').strip()

    # Update cart item details
    cart_item.quantity = new_quantity
    cart_item.customization = new_customization
    db.session.commit()

    flash('Cart item updated successfully!', 'success')
    return redirect(url_for('cart_management'))



@app.route('/delete_cart/<int:cart_id>', methods=['POST'])
@login_required
def delete_cart(cart_id):
    cart_item = Cart.query.get_or_404(cart_id)

    # Ensure the user owns the cart item
    if cart_item.user_id != current_user.id:
        flash('Unauthorized action!', 'danger')
        return redirect(url_for('cart_management'))

    # Delete the cart item
    db.session.delete(cart_item)
    db.session.commit()
    flash('Cart item removed successfully!', 'success')
    return redirect(url_for('cart_management'))


@app.route('/update_order_status/<int:order_id>', methods=['POST'])
@login_required
def update_order_status(order_id):
    # Check if the current user is an admin
    if current_user.role != 'Admin':  # Ensure only admins can update order status
        flash('Unauthorized access!', 'danger')
        return redirect(url_for('orders_management'))

    order = Order.query.get_or_404(order_id)

    # Update the order status
    new_status = request.form.get('status')
    if new_status not in ['Pending', 'Approved', 'Rejected', 'Completed']:
        flash('Invalid status selected!', 'danger')
        return redirect(url_for('orders_management'))

    # If the new status is 'Completed' and payment method is 'Cash', update payment status
    if new_status == 'Completed' and order.payment_method == 'cash':
        order.payment_status = 'Completed'

    order.status = new_status
    db.session.commit()

    flash(f'Order {order.id} status updated to {new_status}!', 'success')
    return redirect(url_for('orders_management'))




if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
