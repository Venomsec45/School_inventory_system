from locust import HttpUser, task, between

EMPLOYEE_USERNAME = "Lee Kim"
EMPLOYEE_PASSWORD = "LeeKR543!"
EMPLOYEE_BIRTHDAY = "2002-07-10"

ADMIN_USERNAME = "michael Rolins"
ADMIN_PASSWORD = "NewPass9876!1"
BIRTHDAY = "2003-12-08"

TEST_ITEM_ID = 17
TEST_CATEGORY_ID = "CAT001"
TEST_SUPPLIER_ID = "SUP001"
TEST_USER_ID = 2
TEST_SALE_ID = 1

RUN_WRITE_TASKS = False


class EmployeeUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self) -> None:
        self.client.post("/v1/auth/login", json={
            "username": EMPLOYEE_USERNAME,
            "password": EMPLOYEE_PASSWORD,
            "birthday": EMPLOYEE_BIRTHDAY,
        })

    @task(3)
    def dashboard(self) -> None:
        self.client.get("/dashboard")

    @task(3)
    def list_items(self) -> None:
        self.client.get("/v1/items", params={"limit": 100, "offset": 0})

    @task(2)
    def low_stock_items(self) -> None:
        self.client.get("/v1/items/low-stock")

    @task(2)
    def get_item(self) -> None:
        self.client.get(f"/v1/items/{TEST_ITEM_ID}")

    @task(2)
    def list_suppliers(self) -> None:
        self.client.get("/v1/suppliers", params={"limit": 100, "offset": 0})

    @task(2)
    def list_stock_movements(self) -> None:
        self.client.get("/v1/stock-movements", params={"item_id": TEST_ITEM_ID, "limit": 100, "offset": 0})

    @task(1)
    def create_stock_movement(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.post("/v1/stock-movements", json={
            "item_id": TEST_ITEM_ID, "price": 10.5, "quantity": 1, "reason": "restock",
        })

    @task(2)
    def list_sales(self) -> None:
        self.client.get("/v1/sales", params={"limit": 100, "offset": 0})

    @task(1)
    def create_sale(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.post("/v1/sales", json={
            "item_id": TEST_ITEM_ID, "price": 10.5, "quantity": 1,
        })

    @task(2)
    def inventory_report(self) -> None:
        self.client.get("/v1/reports/inventory")

    @task(2)
    def sales_report(self) -> None:
        self.client.get("/v1/reports/sales", params={"start_date": "2026-01-01", "end_date": "2026-12-31"})

    @task(2)
    def my_profile(self) -> None:
        self.client.get("/v1/users/me")

    @task(1)
    def update_my_profile(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.patch("/v1/users/me", json={"birthday": "2002-07-10"})


class AdminUser(HttpUser):
    wait_time = between(2, 5)

    def on_start(self) -> None:
        self.client.post("/v1/auth/login", json={
            "username": ADMIN_USERNAME,
            "password": ADMIN_PASSWORD,
            "birthday": BIRTHDAY,
        })

    @task(3)
    def list_users(self) -> None:
        self.client.get("/v1/users", params={"limit": 100, "offset": 0})

    @task(2)
    def list_items(self) -> None:
        self.client.get("/v1/items", params={"limit": 100, "offset": 0})

    @task(2)
    def list_suppliers(self) -> None:
        self.client.get("/v1/suppliers", params={"limit": 100, "offset": 0})

    @task(2)
    def inventory_report(self) -> None:
        self.client.get("/v1/reports/inventory")

    @task(1)
    def create_item(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.post("/v1/items", json={
            "item_name": "Locust Test Item",
            "description": "Created by load test",
            "supplier_id": TEST_SUPPLIER_ID,
            "manufacturer_id": 1,
            "category_id": TEST_CATEGORY_ID,
        })

    @task(1)
    def update_item(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.patch(f"/v1/items/{TEST_ITEM_ID}", json={"description": "Updated by locust"})

    @task(1)
    def replace_item(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.put(f"/v1/items/{TEST_ITEM_ID}", json={
            "item_name": "Locust Test Item",
            "description": "Replaced by load test",
            "supplier_id": TEST_SUPPLIER_ID,
            "manufacturer_id": 1,
            "category_id": TEST_CATEGORY_ID,
        })

    @task(1)
    def delete_item(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.delete(f"/v1/items/{TEST_ITEM_ID}")

    @task(1)
    def replace_category(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.put(f"/v1/categories/{TEST_CATEGORY_ID}", json={"category": "Office Supplies"})

    @task(1)
    def update_category(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.patch(f"/v1/categories/{TEST_CATEGORY_ID}", json={"category": "Office Supplies"})

    @task(1)
    def create_supplier(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.post("/v1/suppliers", json={"supplier_id": TEST_SUPPLIER_ID, "supplier_name": "Acme Supplies"})

    @task(1)
    def replace_supplier(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.put(f"/v1/suppliers/{TEST_SUPPLIER_ID}", json={"supplier_name": "Acme Supplies Co"})

    @task(1)
    def update_supplier(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.patch(f"/v1/suppliers/{TEST_SUPPLIER_ID}", json={"supplier_name": "Acme Supplies Co"})

    @task(1)
    def delete_supplier(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.delete(f"/v1/suppliers/{TEST_SUPPLIER_ID}")

    @task(1)
    def void_sale(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.patch(f"/v1/sales/{TEST_SALE_ID}/void")

    @task(1)
    def create_user(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.post("/v1/users", json={
            "username": "locust_test_user", "password": "TempPass123!",
            "birthday": "2000-05-15", "role": "employee",
        })

    @task(1)
    def replace_user(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.put(f"/v1/users/{TEST_USER_ID}", json={
            "username": "locust_test_user", "birthday": "2000-05-15", "role": "employee",
        })

    @task(1)
    def change_user_role(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.patch(f"/v1/users/{TEST_USER_ID}/role", json={"role": "employee"})

    @task(1)
    def delete_user(self) -> None:
        if not RUN_WRITE_TASKS:
            return
        self.client.delete(f"/v1/users/{TEST_USER_ID}")
