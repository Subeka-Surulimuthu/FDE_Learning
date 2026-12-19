from typing import Optional

from pydantic import BaseModel, Field, ValidationError


class AmazonProductListing(BaseModel):
    product_id: int
    amount: int = Field(gt=0)
    quantity: int = Field(gt=0)
    review_count: int = Field(ge=1, le=5)
    description: Optional[str] = None


if __name__ == '__main__':
    good_product = AmazonProductListing(
        product_id=1001,
        amount=2500,
        quantity=10,
        review_count=4,
        description='Wireless Bluetooth headphones'
    )
    print('Valid product:')
    print(good_product.model_dump())

    bad_products = [
        {
            'product_id': 'prod',
            'amount': 2500,
            'quantity': 10,
            'review_count': 4
        },
        {
            'product_id': 1002,
            'amount': -500,
            'quantity': 10,
            'review_count': 4
        },
        {
            'product_id': 1003,
            'amount': 2500,
            'quantity': 0,
            'review_count': 4
        },
        {
            'product_id': 1004,
            'amount': 2500,
            'quantity': 10,
            'review_count': 6
        },
        {
            'product_id': 1005,
            'amount': -2500,
            'quantity': 10,
            'review_count': 0
        }
    ]

    print('\nBad products:')
    for data in bad_products:
        try:
            AmazonProductListing(**data)
        except ValidationError as error:
            print(error)

    