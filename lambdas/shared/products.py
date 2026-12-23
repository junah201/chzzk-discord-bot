# 상품 코드: (추가 슬롯 수, 가격)
SLOT_PRODUCTS = {"SLOT_5": (5, 3000), "SLOT_10": (10, 5000)}
MONTHLY_SUB = "MONTHLY_SUB_2000"
MONTHLY_SUB_AMOUNT = 2000
SUBSCRIPTION_MAX_LIMIT = 250
DEFAULT_MAX_LIMIT = 5


def product_amount(product_type: str) -> int | None:
    """상품 가격을 반환합니다. 모르는 상품이면 None을 반환합니다."""
    if product_type == MONTHLY_SUB:
        return MONTHLY_SUB_AMOUNT
    if product_type in SLOT_PRODUCTS:
        return SLOT_PRODUCTS[product_type][1]
    return None


def product_label(product_type: str) -> str:
    if product_type == MONTHLY_SUB:
        return "월 정기 구독"
    return f"슬롯 추가 {SLOT_PRODUCTS[product_type][0]}개"
