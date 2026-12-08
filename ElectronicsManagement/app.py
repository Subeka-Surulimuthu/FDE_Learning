import csv
import os
import tempfile
import uuid
from contextlib import asynccontextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field, ValidationError


INVENTORY_CSV_PATH = Path(__file__).with_name("inventory.csv")
CSV_FIELDNAMES = [
    "product_id",
    "product_name",
    "category",
    "unit_price",
    "quantity",
    "reorder_level",
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_inventory_file()
    print("Inventory API: http://localhost:8000/products", flush=True)
    print("Swagger docs: http://localhost:8000/docs", flush=True)
    yield


app = FastAPI(
    title="Electronics Inventory API",
    description="Manage product inventory using a CSV file as persistent storage.",
    version="1.0.0",
    lifespan=lifespan,
)


class ProductCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    product_name: str = Field(min_length=1)
    category: str = Field(min_length=1)
    unit_price: Decimal = Field(gt=0, decimal_places=2)
    quantity: int = Field(ge=0, strict=True)
    reorder_level: int = Field(ge=0, strict=True)


class ProductReplace(ProductCreate):
    pass


class ProductPatch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    product_name: str | None = Field(default=None, min_length=1)
    category: str | None = Field(default=None, min_length=1)
    unit_price: Decimal | None = Field(
        default=None,
        gt=0,
        decimal_places=2,
    )
    quantity: int | None = Field(default=None, ge=0, strict=True)
    reorder_level: int | None = Field(default=None, ge=0, strict=True)


class StockMovement(BaseModel):
    quantity: int = Field(gt=0, strict=True)


def ensure_inventory_file() -> None:
    if not INVENTORY_CSV_PATH.exists() or INVENTORY_CSV_PATH.stat().st_size == 0:
        write_products([])


def read_products() -> list[dict[str, object]]:
    ensure_inventory_file()
    with INVENTORY_CSV_PATH.open(
        mode="r",
        newline="",
        encoding="utf-8",
    ) as csvfile:
        reader = csv.DictReader(csvfile)
        if reader.fieldnames != CSV_FIELDNAMES:
            raise RuntimeError(
                f"Inventory CSV must have this header: {','.join(CSV_FIELDNAMES)}"
            )

        products = []
        for line_number, row in enumerate(reader, start=2):
            try:
                products.append(
                    {
                        "product_id": row["product_id"],
                        "product_name": row["product_name"],
                        "category": row["category"],
                        "unit_price": Decimal(row["unit_price"]),
                        "quantity": int(row["quantity"]),
                        "reorder_level": int(row["reorder_level"]),
                    }
                )
            except (KeyError, ValueError, InvalidOperation) as error:
                raise ValueError(
                    f"Invalid inventory data on CSV line {line_number}."
                ) from error
        return products


def write_products(products: list[dict[str, object]]) -> None:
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
                    **product,
                    "unit_price": format(Decimal(product["unit_price"]), "f"),
                }
                for product in products
            )

        os.replace(temporary_path, INVENTORY_CSV_PATH)
        temporary_path = None
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def find_product(products: list[dict[str, object]], product_id: str):
    return next(
        (product for product in products if product["product_id"] == product_id),
        None,
    )


def validate_unique_name(
    products: list[dict[str, object]],
    product_name: str,
    excluding_id: str | None = None,
) -> None:
    duplicate = any(
        str(product["product_name"]).casefold() == product_name.casefold()
        and product["product_id"] != excluding_id
        for product in products
    )
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A product with this name already exists.",
        )


def generate_product_id(products: list[dict[str, object]]) -> str:
    existing_ids = {str(product["product_id"]) for product in products}
    product_id = f"PRD-{uuid.uuid4()}"
    while product_id in existing_ids:
        product_id = f"PRD-{uuid.uuid4()}"
    return product_id


def updated_product(
    products: list[dict[str, object]],
    product_id: str,
    changes: dict[str, object],
) -> dict[str, object]:
    existing = find_product(products, product_id)
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product '{product_id}' was not found.",
        )

    values = {field: existing[field] for field in CSV_FIELDNAMES if field != "product_id"}
    values.update(changes)
    try:
        validated = ProductCreate.model_validate(values)
    except ValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=error.errors(),
        ) from error

    validate_unique_name(products, validated.product_name, product_id)
    changed = {
        "product_id": product_id,
        **validated.model_dump(),
    }
    products[products.index(existing)] = changed
    write_products(products)
    return changed


@app.get("/products")
def get_products(
    category: Annotated[str | None, Query()] = None,
    low_stock: bool | None = None,
) -> list[dict[str, object]]:
    products = read_products()
    return [
        product
        for product in products
        if (category is None or str(product["category"]).casefold() == category.casefold())
        and (
            low_stock is None
            or (int(product["quantity"]) <= int(product["reorder_level"])) == low_stock
        )
    ]


@app.get("/products/{product_id}")
def get_product(product_id: str) -> dict[str, object]:
    product = find_product(read_products(), product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product '{product_id}' was not found.",
        )
    return product


@app.post("/products", status_code=status.HTTP_201_CREATED)
def create_product(product: ProductCreate) -> dict[str, object]:
    products = read_products()
    validate_unique_name(products, product.product_name)
    created = {
        "product_id": generate_product_id(products),
        **product.model_dump(),
    }
    products.append(created)
    write_products(products)
    return created


@app.put("/products/{product_id}")
def replace_product(product_id: str, product: ProductReplace) -> dict[str, object]:
    return updated_product(product_id=product_id, products=read_products(), changes=product.model_dump())


@app.patch("/products/{product_id}")
def patch_product(product_id: str, product: ProductPatch) -> dict[str, object]:
    changes = product.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide at least one product field to update.",
        )
    return updated_product(product_id=product_id, products=read_products(), changes=changes)


@app.delete(
    "/products/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_product(product_id: str) -> Response:
    products = read_products()
    product = find_product(products, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product '{product_id}' was not found.",
        )
    if int(product["quantity"]) != 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A product can be deleted only when its quantity is zero.",
        )

    write_products(
        [item for item in products if item["product_id"] != product_id]
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/products/{product_id}/sell")
def sell_product(product_id: str, movement: StockMovement) -> dict[str, object]:
    products = read_products()
    product = find_product(products, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product '{product_id}' was not found.",
        )
    if movement.quantity > int(product["quantity"]):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Sale quantity exceeds available stock.",
        )

    remaining_quantity = int(product["quantity"]) - movement.quantity
    product["quantity"] = remaining_quantity
    write_products(products)
    return {
        "product_id": product_id,
        "sold_quantity": movement.quantity,
        "remaining_quantity": remaining_quantity,
        "total_amount": Decimal(product["unit_price"]) * movement.quantity,
    }


@app.post("/products/{product_id}/restock")
def restock_product(product_id: str, movement: StockMovement) -> dict[str, object]:
    products = read_products()
    product = find_product(products, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product '{product_id}' was not found.",
        )

    new_quantity = int(product["quantity"]) + movement.quantity
    product["quantity"] = new_quantity
    write_products(products)
    return {
        "product_id": product_id,
        "added_quantity": movement.quantity,
        "new_quantity": new_quantity,
    }


ensure_inventory_file()
