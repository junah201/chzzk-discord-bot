export const BANK_ACCOUNT = {
  bank: "IBK기업은행",
  holder: "김준아",
  number: "09550105001017",
};

export const MONTHLY_SUB = "MONTHLY_SUB_2000";

export const PRODUCTS = [
  {
    type: "SLOT_5",
    planId: "slot-5",
    name: "슬롯 추가 5개",
    amount: 3000,
    description: "한 번 결제하면 계속 유지됩니다.",
  },
  {
    type: "SLOT_10",
    planId: "slot-10",
    name: "슬롯 추가 10개",
    amount: 5000,
    description: "한 번 결제하면 계속 유지됩니다.",
  },
  {
    type: MONTHLY_SUB,
    planId: "subscription",
    name: "월 정기 구독",
    amount: 2000,
    description: "슬롯 250개와 구독자 전용 기능을 한 달 동안 씁니다.",
  },
] as const;

export type ProductType = (typeof PRODUCTS)[number]["type"];

export const MAX_DEPOSITOR_NAME_LENGTH = 20;

export function getProductName(type: string) {
  return PRODUCTS.find((product) => product.type === type)?.name ?? type;
}

export function formatPrice(amount: number) {
  return `₩${amount.toLocaleString("ko-KR")}`;
}
