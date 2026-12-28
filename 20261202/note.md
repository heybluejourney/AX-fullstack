# 개인미션 - 카페 시스템 엔티티 관계 예시

카페 메뉴판, 재료 매입관리, 포장용품을 주제로 1:1, 1:N, N:M 관계를 정리했다.

## 1:1 관계 — 메뉴 ↔ 영양정보
- 메뉴 상품 1개는 영양정보(칼로리, 당류, 카페인 등) 1개만 가진다.
- 영양정보는 메뉴 없이는 존재하지 않는다.

```
MENU (menu_id PK, name, price)
NUTRITION (menu_id PK/FK, calories, sugar, caffeine)
```

## 1:N 관계 — 카테고리 ↔ 메뉴
- 카테고리 하나(커피, 논커피, 디저트)에 여러 메뉴가 속한다.
- 메뉴는 하나의 카테고리에만 속한다.

```
CATEGORY (category_id PK, name)
MENU (menu_id PK, name, price, category_id FK)
```
- 같은 방식으로 공급업체 ↔ 재료(한 업체가 여러 재료 공급)도 1:N.

## N:M 관계 — 메뉴 ↔ 재료 (레시피)
- 라떼는 우유·에스프레소·시럽 등 여러 재료를 쓰고, 우유는 여러 메뉴에 쓰인다.
- 연결 테이블이 필요하다.

```
MENU (menu_id PK, name, price)
INGREDIENT (ingredient_id PK, name, unit, stock)
RECIPE (menu_id FK, ingredient_id FK, quantity)   -- 복합 PK
```

## 포장용품 관계
- 메뉴 ↔ 포장용품: N:M (아이스 아메리카노는 컵+뚜껑+빨대, 컵은 여러 메뉴에 사용)
  ```
  PACKAGING (packaging_id PK, name, stock)
  MENU_PACKAGING (menu_id FK, packaging_id FK, quantity)
  ```
- 공급업체 ↔ 포장용품: 1:N

## 매입관리 관계
- 매입(발주) ↔ 매입상세: 1:N (발주서 한 장에 여러 품목)
- 매입상세 ↔ 품목(재료/포장용품): 각 상세 행은 품목 하나를 가리킴

```
SUPPLIER (supplier_id PK, name, phone)
PURCHASE (purchase_id PK, supplier_id FK, date)
PURCHASE_DETAIL (purchase_id FK, item_id FK, quantity, unit_price)
```

## 전체 관계 요약

| 관계 | 유형 |
|---|---|
| 메뉴 – 영양정보 | 1:1 |
| 카테고리 – 메뉴 | 1:N |
| 공급업체 – 재료/포장용품 | 1:N |
| 매입 – 매입상세 | 1:N |
| 메뉴 – 재료 (레시피) | N:M |
| 메뉴 – 포장용품 | N:M |

**정리:** 메뉴판(판매) → 레시피/포장(생산) → 재료·포장용품(재고) → 매입(공급업체) 순으로 연결된다. 판매 시 재고가 차감되고, 재고가 부족하면 매입하는 흐름으로 설계할 수 있다.

---

# 카페 엔티티로 보는 키 개념

## 기본 개념
| 키 | 의미 |
|---|---|
| 슈퍼키 | 튜플을 유일하게 식별하는 속성(들)의 집합 (최소성 불필요) |
| **후보키** | 유일성 + **최소성**을 만족하는 키. 기본키가 될 수 있는 후보들 |
| **기본키(PK)** | 후보키 중 선택된 대표 키. NULL 불가, 중복 불가 |
| **대체키** | 후보키 중 기본키로 선택되지 않은 나머지 |
| 외래키(FK) | 다른 테이블의 기본키를 참조하는 속성 |
| 복합키 | 2개 이상 속성을 합쳐 만든 키 |

## 예시 1: SUPPLIER (공급업체)

```
SUPPLIER (supplier_id, business_no, name, phone, address)
```

- 슈퍼키: {supplier_id}, {business_no}, {supplier_id, name}, {business_no, phone} ...
- **후보키**: `supplier_id`, `business_no`(사업자등록번호)
  - 둘 다 단독으로 업체를 유일하게 식별하고, 더 줄일 수 없음
  - `name`은 동명 업체가 있을 수 있어 후보키가 아님
- **기본키**: `supplier_id` (짧고 변하지 않는 인공키)
- **대체키**: `business_no` (UNIQUE 제약으로 유지)

## 예시 2: MENU (메뉴)

```
MENU (menu_id, menu_code, name, price, category_id)
```

- 후보키: `menu_id`, `menu_code`(POS 상품코드)
- 기본키: `menu_id`
- 대체키: `menu_code`
- `name`은 "아메리카노(HOT)", "아메리카노(ICE)"처럼 겹칠 수 있어 후보키 아님
- `category_id`는 **외래키** (CATEGORY 참조)

## 예시 3: RECIPE (복합키)

```
RECIPE (menu_id, ingredient_id, quantity)
```

- 후보키: {`menu_id`, `ingredient_id`} 조합
  - 하나만으로는 유일하지 않음 (라떼에 재료 여러 개, 우유는 메뉴 여러 개)
- 기본키: {`menu_id`, `ingredient_id`} **복합 기본키**
- 각각 MENU, INGREDIENT를 참조하는 **외래키**이기도 함 (기본키이면서 외래키)

## 예시 4: INGREDIENT (재료)

```
INGREDIENT (ingredient_id, barcode, name, unit, stock)
```

- 후보키: `ingredient_id`, `barcode`
- 기본키: `ingredient_id` / 대체키: `barcode`
- `name`("우유")은 브랜드·용량별로 중복될 수 있으므로 후보키 부적합

## SQL로 표현

```sql
CREATE TABLE SUPPLIER (
    supplier_id  INT PRIMARY KEY,          -- 기본키
    business_no  VARCHAR(12) NOT NULL UNIQUE, -- 대체키
    name         VARCHAR(50),
    phone        VARCHAR(20)
);

CREATE TABLE RECIPE (
    menu_id        INT,
    ingredient_id  INT,
    quantity       DECIMAL(8,2),
    PRIMARY KEY (menu_id, ingredient_id),   -- 복합 기본키
    FOREIGN KEY (menu_id) REFERENCES MENU(menu_id),             -- 외래키
    FOREIGN KEY (ingredient_id) REFERENCES INGREDIENT(ingredient_id)
);
```

## 한눈에 정리

```
후보키 (유일성 + 최소성)
 ├─ 기본키 : 선택된 대표 (supplier_id)
 └─ 대체키 : 선택되지 못한 나머지 (business_no)

외래키 : 다른 테이블의 기본키를 참조 (MENU.category_id → CATEGORY)
```

**기본키 선택 기준:** 변하지 않을 것, NULL이 없을 것, 짧을 것 → 사업자번호처럼 바뀔 수 있거나 긴 값보다 인공키(`supplier_id`)를 기본키로 쓰는 경우가 많다.
