import csv
import os
import socket
import tempfile
from contextlib import asynccontextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_serializer


INVENTORY_CSV_PATH = Path(__file__).with_name("inventory.csv")
PRODUCT_ID_COUNTER_PATH = Path(__file__).with_name("product_id_counter.txt")
SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8000
CSV_FIELDNAMES = [
    "product_id",
    "product_name",
    "category",
    "unit_price",
    "quantity",
    "reorder_level",
]
SAMPLE_PRODUCTS = [
    {
        "product_id": "201",
        "product_name": "Keyboard",
        "category": "Accessories",
        "unit_price": "800",
        "quantity": "15",
        "reorder_level": "5",
    },
    {
        "product_id": "202",
        "product_name": "Mouse",
        "category": "Accessories",
        "unit_price": "450",
        "quantity": "4",
        "reorder_level": "5",
    },
    {
        "product_id": "203",
        "product_name": "Monitor",
        "category": "Displays",
        "unit_price": "9500",
        "quantity": "8",
        "reorder_level": "2",
    },
]


class Product(BaseModel):
    product_id: str
    product_name: str
    category: str
    unit_price: Decimal
    quantity: int
    reorder_level: int

    @field_serializer("unit_price", when_used="json")
    def serialize_unit_price(self, value: Decimal) -> float:
        return float(value)


class ProductCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    product_name: str = Field(min_length=1)
    category: str = Field(min_length=1)
    unit_price: Decimal = Field(gt=0, decimal_places=2)
    quantity: int = Field(ge=0, strict=True)
    reorder_level: int = Field(ge=0, strict=True)


class ProductPatch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    product_name: str | None = Field(default=None, min_length=1)
    category: str | None = Field(default=None, min_length=1)
    unit_price: Decimal | None = Field(default=None, gt=0, decimal_places=2)
    quantity: int | None = Field(default=None, ge=0, strict=True)
    reorder_level: int | None = Field(default=None, ge=0, strict=True)


class StockMovement(BaseModel):
    quantity: int = Field(gt=0, strict=True)


class SaleResult(BaseModel):
    product_id: str
    sold_quantity: int
    remaining_quantity: int
    total_amount: Decimal

    @field_serializer("total_amount", when_used="json")
    def serialize_total_amount(self, value: Decimal) -> float:
        return float(value)


class RestockResult(BaseModel):
    product_id: str
    added_quantity: int
    new_quantity: int


def ensure_inventory_file() -> None:
    if INVENTORY_CSV_PATH.exists():
        return

    INVENTORY_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    with INVENTORY_CSV_PATH.open("w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        writer.writerows(SAMPLE_PRODUCTS)


def write_products(products: list[Product]) -> None:
    INVENTORY_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            newline="",
            encoding="utf-8",
            dir=INVENTORY_CSV_PATH.parent,
            suffix=".tmp",
            delete=False,
        ) as csvfile:
            temporary_path = Path(csvfile.name)
            writer = csv.DictWriter(csvfile, fieldnames=CSV_FIELDNAMES)
            writer.writeheader()
            writer.writerows(
                {
                    **product.model_dump(),
                    "unit_price": format(product.unit_price, "f"),
                }
                for product in products
            )

        os.replace(temporary_path, INVENTORY_CSV_PATH)
        temporary_path = None
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def write_product_id_counter(last_id: int) -> None:
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=PRODUCT_ID_COUNTER_PATH.parent,
            suffix=".tmp",
            delete=False,
        ) as counter_file:
            temporary_path = Path(counter_file.name)
            counter_file.write(f"{last_id}\n")

        os.replace(temporary_path, PRODUCT_ID_COUNTER_PATH)
        temporary_path = None
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def last_product_id(products: list[Product]) -> int:
    numeric_ids = [
        int(product.product_id)
        for product in products
        if product.product_id.isdecimal()
    ]
    csv_last_id = max(numeric_ids, default=200)

    if not PRODUCT_ID_COUNTER_PATH.exists():
        write_product_id_counter(csv_last_id)
        return csv_last_id

    try:
        stored_last_id = int(PRODUCT_ID_COUNTER_PATH.read_text(encoding="utf-8").strip())
    except ValueError as error:
        raise RuntimeError("Product ID counter file must contain an integer.") from error

    last_id = max(csv_last_id, stored_last_id)
    if last_id != stored_last_id:
        write_product_id_counter(last_id)
    return last_id


def find_available_port(host: str, preferred_port: int) -> int:
    for port in range(preferred_port, preferred_port + 100):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
            try:
                server_socket.bind((host, port))
            except OSError:
                continue
            return port

    raise OSError(
        f"No available port found between {preferred_port} and {preferred_port + 99}."
    )


def read_products() -> list[Product]:
    ensure_inventory_file()
    products = []

    with INVENTORY_CSV_PATH.open("r", newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)
        if reader.fieldnames != CSV_FIELDNAMES:
            raise RuntimeError(
                f"Inventory CSV must have this header: {','.join(CSV_FIELDNAMES)}"
            )

        for line_number, row in enumerate(reader, start=2):
            try:
                products.append(
                    Product(
                        product_id=row["product_id"],
                        product_name=row["product_name"],
                        category=row["category"],
                        unit_price=Decimal(row["unit_price"]),
                        quantity=int(row["quantity"]),
                        reorder_level=int(row["reorder_level"]),
                    )
                )
            except (KeyError, TypeError, ValueError, InvalidOperation) as error:
                raise ValueError(
                    f"Invalid inventory data on CSV line {line_number}."
                ) from error

    return products


def find_product(products: list[Product], product_id: str) -> Product | None:
    return next(
        (product for product in products if product.product_id == product_id),
        None,
    )


def require_product(products: list[Product], product_id: str) -> Product:
    product = find_product(products, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product '{product_id}' was not found.",
        )
    return product


def validate_unique_name(
    products: list[Product],
    product_name: str,
    excluding_id: str | None = None,
) -> None:
    duplicate = any(
        product.product_name.casefold() == product_name.casefold()
        and product.product_id != excluding_id
        for product in products
    )
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A product with this name already exists.",
        )


def generate_product_id(products: list[Product]) -> str:
    product_id = last_product_id(products) + 1
    write_product_id_counter(product_id)
    return str(product_id)


def update_product(
    product_id: str,
    changes: dict[str, object],
) -> Product:
    products = read_products()
    existing = require_product(products, product_id)
    values = existing.model_dump(exclude={"product_id"})
    values.update(changes)
    try:
        validated = ProductCreate.model_validate(values)
    except ValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=error.errors(),
        ) from error

    validate_unique_name(products, validated.product_name, excluding_id=product_id)
    updated = Product(product_id=product_id, **validated.model_dump())
    products[products.index(existing)] = updated
    write_products(products)
    return updated


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_inventory_file()
    last_product_id(read_products())
    yield


app = FastAPI(
    title="Inventory Stock Management API",
    description="Read product inventory from a CSV file.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/products", response_model=list[Product])
def get_products(
    category: Annotated[str | None, Query()] = None,
    low_stock: bool | None = None,
) -> list[Product]:
    products = read_products()
    return [
        product
        for product in products
        if (
            category is None
            or product.category.casefold() == category.casefold()
        )
        and (
            low_stock is None
            or (product.quantity <= product.reorder_level) == low_stock
        )
    ]


@app.get("/products/{product_id}", response_model=Product)
def get_product(product_id: str) -> Product:
    return require_product(read_products(), product_id)


@app.post(
    "/products",
    response_model=Product,
    status_code=status.HTTP_201_CREATED,
)
def create_product(product: ProductCreate) -> Product:
    products = read_products()
    validate_unique_name(products, product.product_name)
    created = Product(
        product_id=generate_product_id(products),
        **product.model_dump(),
    )
    products.append(created)
    write_products(products)
    return created


@app.put("/products/{product_id}", response_model=Product)
def replace_product(product_id: str, product: ProductCreate) -> Product:
    return update_product(product_id, product.model_dump())


@app.patch("/products/{product_id}", response_model=Product)
def patch_product(product_id: str, product: ProductPatch) -> Product:
    changes = product.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide at least one product field to update.",
        )
    return update_product(product_id, changes)


@app.delete(
    "/products/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_product(product_id: str) -> Response:
    products = read_products()
    product = require_product(products, product_id)
    if product.quantity != 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A product can be deleted only when its quantity is zero.",
        )

    write_products(
        [item for item in products if item.product_id != product_id]
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post(
    "/products/{product_id}/sell",
    response_model=SaleResult,
)
def sell_product(product_id: str, movement: StockMovement) -> SaleResult:
    products = read_products()
    product = require_product(products, product_id)
    if movement.quantity > product.quantity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Sale quantity exceeds available stock.",
        )

    remaining_quantity = product.quantity - movement.quantity
    updated = product.model_copy(update={"quantity": remaining_quantity})
    products[products.index(product)] = updated
    write_products(products)
    return SaleResult(
        product_id=product_id,
        sold_quantity=movement.quantity,
        remaining_quantity=remaining_quantity,
        total_amount=product.unit_price * movement.quantity,
    )


@app.post(
    "/products/{product_id}/restock",
    response_model=RestockResult,
)
def restock_product(product_id: str, movement: StockMovement) -> RestockResult:
    products = read_products()
    product = require_product(products, product_id)
    new_quantity = product.quantity + movement.quantity
    updated = product.model_copy(update={"quantity": new_quantity})
    products[products.index(product)] = updated
    write_products(products)
    return RestockResult(
        product_id=product_id,
        added_quantity=movement.quantity,
        new_quantity=new_quantity,
    )


if __name__ == "__main__":
    import uvicorn

    port = find_available_port(SERVER_HOST, SERVER_PORT)
    print(f"Inventory API server running on port {port}.", flush=True)
    print(f"Products API: http://localhost:{port}/products", flush=True)
    print(f"Swagger docs: http://localhost:{port}/docs", flush=True)
    uvicorn.run(app, host=SERVER_HOST, port=port)
