# 질문 정리

---

## 1. Pydantic 이게 뭐야?

Pydantic은 **파이썬에서 데이터가 올바른 형태인지 자동으로 검사해 주는 라이브러리**예요.

파이썬은 원래 타입을 강제하지 않아서, "나이"에 숫자 대신 문자열이 들어와도 그냥 넘어가요. Pydantic은 "이 데이터는 이런 모양이어야 해"라고 정해 두면, 들어온 데이터를 그 틀에 맞춰 검사하고 필요하면 변환까지 해 줍니다.

### 간단한 예시

```python
from pydantic import BaseModel

class User(BaseModel):
    name: str
    age: int
    email: str

# 정상 데이터
user = User(name="민수", age="25", email="a@b.com")
print(user.age)   # 25  ← 문자열 "25"를 숫자 25로 자동 변환

# 잘못된 데이터
User(name="민수", age="스물다섯", email="a@b.com")
# ❌ ValidationError: age는 정수여야 합니다
```

클래스에 타입만 적어 두면 검사가 저절로 이뤄진다는 게 핵심이에요.

### 주로 어디에 쓰나요?

- **API 개발**: FastAPI가 Pydantic 위에 만들어져 있어요. 클라이언트가 보낸 JSON 요청을 검사하고, 잘못된 값이 오면 자동으로 에러 응답을 돌려줍니다.
- **설정 파일·환경변수 읽기**: `.env` 파일의 값들을 타입에 맞게 불러올 때 써요.
- **외부 데이터 처리**: 다른 서비스 API 응답이나 사용자 입력처럼 믿을 수 없는 데이터를 다룰 때요.
- **AI/LLM 앱**: AI가 돌려준 답을 정해진 JSON 구조로 받아낼 때 많이 씁니다.

한 줄로 말하면, **"데이터의 입구에 세워 두는 검문소"**라고 생각하면 돼요. 잘못된 데이터가 프로그램 안쪽까지 들어와서 엉뚱한 곳에서 오류를 내기 전에 입구에서 미리 걸러 줍니다.

---

## 2. 카멜케이스, 스네이크케이스는?

둘 다 **여러 단어를 띄어쓰기 없이 하나의 이름으로 붙여 쓰는 방법**이에요. 변수명이나 함수명에는 공백을 쓸 수 없어서 이런 규칙을 씁니다.

| 이름 | 모양 | 규칙 |
|---|---|---|
| **카멜케이스** (camelCase) | `userName`, `getUserInfo` | 첫 단어는 소문자, 이후 단어의 첫 글자만 대문자 |
| **스네이크케이스** (snake_case) | `user_name`, `get_user_info` | 전부 소문자, 단어 사이를 `_`로 연결 |

이름은 생김새에서 왔어요. 카멜케이스는 중간중간 솟은 대문자가 **낙타 등의 혹** 같고, 스네이크케이스는 바닥에 깔린 `_`가 **기어가는 뱀** 같다고 해서 붙은 이름이에요.

### 함께 알아두면 좋은 것들

- **파스칼케이스** (PascalCase): `UserName`처럼 첫 글자도 대문자. 주로 클래스 이름에 써요. (Pydantic 예시의 `class User(BaseModel)`의 `BaseModel`이 이 방식이에요)
- **케밥케이스** (kebab-case): `user-name`처럼 `-`로 연결. URL이나 CSS 클래스명에 많이 써요.
- **상수 표기** (SCREAMING_SNAKE_CASE): `MAX_COUNT`처럼 전부 대문자. 바뀌지 않는 값에 써요.

### 언어마다 관습이 달라요

- **파이썬**: 변수·함수는 snake_case, 클래스는 PascalCase
- **자바스크립트·자바**: 변수·함수는 camelCase, 클래스는 PascalCase

풀스택 개발에서는 이 차이 때문에 자주 부딪혀요. 예를 들어 파이썬 백엔드는 `user_name`을 쓰는데 자바스크립트 프론트엔드는 `userName`을 기대하는 경우죠. Pydantic은 이럴 때 파이썬 코드에서는 `user_name`으로 쓰면서 JSON으로 주고받을 때는 `userName`으로 자동 변환하는 기능(alias)을 제공해서, 양쪽 관습을 모두 지킬 수 있게 해 줍니다.

---

## 3. 코드 생성 규칙 (HTML) 설명

> **코드 생성 규칙 — HTML**
> - 시맨틱 태그 사용 (header, nav, main, section, article, footer)
> - BEM 방법론을 따른 클래스 네이밍
> - 접근성을 위한 ARIA 레이블 포함

이 세 가지는 **HTML을 "보기에만 그럴듯하게"가 아니라 "구조적으로 올바르게" 짜라는 규칙**이에요. AI에게 코드를 시킬 때 이렇게 적어 두면 깔끔하고 관리하기 쉬운 코드가 나옵니다.

### 3-1. 시맨틱 태그 사용

**시맨틱(semantic) = "의미가 있는"**이라는 뜻이에요. 태그 이름만 봐도 그 영역이 무슨 역할인지 알 수 있게 쓰라는 거예요.

```html
<!-- ❌ 의미 없는 div 범벅 -->
<div class="top">
  <div class="menu">...</div>
</div>
<div class="content">...</div>
<div class="bottom">...</div>

<!-- ✅ 시맨틱 태그 -->
<header>
  <nav>...</nav>
</header>
<main>...</main>
<footer>...</footer>
```

| 태그 | 역할 |
|---|---|
| `header` | 페이지나 영역의 머리말 (로고, 제목 등) |
| `nav` | 메뉴, 내비게이션 링크 모음 |
| `main` | 페이지의 핵심 본문 (한 페이지에 하나만) |
| `section` | 주제별로 묶은 구역 |
| `article` | 그 자체로 독립적인 콘텐츠 (블로그 글, 카드 하나 등) |
| `footer` | 꼬리말 (저작권, 연락처 등) |

**왜 쓰나요?** 화면은 똑같아 보여도, 검색엔진이 페이지 구조를 더 잘 이해하고(SEO), 시각장애인이 쓰는 화면 낭독기가 "여기는 메뉴", "여기는 본문" 하고 안내할 수 있어요. 나중에 코드를 읽는 사람도 훨씬 편하고요.

### 3-2. BEM 방법론 클래스 네이밍

**BEM = Block(블록) · Element(요소) · Modifier(변형)**. CSS 클래스 이름을 짓는 규칙이에요.

```
블록__요소--변형
```

- **Block**: 독립적인 부품 (예: `card`)
- **Element**: 블록 안의 구성 요소, `__`(밑줄 두 개)로 연결 (예: `card__title`)
- **Modifier**: 상태나 모양의 변형, `--`(하이픈 두 개)로 연결 (예: `card--featured`)

```html
<article class="card card--featured">
  <img class="card__image" src="sea.jpg" alt="제주 바다">
  <h2 class="card__title">협재 해변</h2>
  <button class="card__button card__button--primary">자세히 보기</button>
</article>
```

**왜 쓰나요?** 클래스 이름만 보고 "아, 이건 card 안에 있는 버튼이고, 강조된 버튼이구나"를 바로 알 수 있어요. 또 `.title` 같은 흔한 이름이 여기저기서 충돌해 스타일이 꼬이는 문제를 막아 줍니다. 케밥케이스·스네이크케이스처럼, BEM도 "이름 짓는 규칙"의 하나라고 보면 돼요.

### 3-3. 접근성을 위한 ARIA 레이블

**ARIA**는 화면을 볼 수 없는 사용자를 위해 **화면 낭독기에 추가 정보를 알려 주는 속성**이에요. 눈으로는 알 수 있지만 코드만으로는 의미가 드러나지 않는 부분을 보충합니다.

```html
<!-- ❌ 아이콘만 있는 버튼: 화면 낭독기는 그냥 "버튼"이라고만 읽음 -->
<button>🔍</button>

<!-- ✅ ARIA 레이블 추가: "검색, 버튼"이라고 읽어 줌 -->
<button aria-label="검색">🔍</button>
```

자주 쓰는 속성들:

| 속성 | 용도 | 예시 |
|---|---|---|
| `aria-label` | 요소의 이름을 알려 줌 | `<nav aria-label="주 메뉴">` |
| `aria-expanded` | 펼침/접힘 상태 | 햄버거 메뉴가 열렸는지 (`true`/`false`) |
| `aria-hidden` | 낭독기가 무시하게 함 | 꾸밈용 아이콘 |
| `aria-current` | 현재 위치 표시 | 메뉴에서 지금 보고 있는 페이지 |

**주의할 점:** ARIA는 "보충제"예요. 시맨틱 태그로 해결되는 건 시맨틱 태그를 먼저 쓰고, 그걸로 부족할 때만 ARIA를 더하는 게 원칙이에요. 예를 들어 `<div role="button">`보다 그냥 `<button>`을 쓰는 게 낫습니다.

### 세 가지를 한 번에 적용하면

```html
<header class="header">
  <nav class="header__nav" aria-label="주 메뉴">
    <a class="header__link header__link--active" href="/" aria-current="page">홈</a>
    <a class="header__link" href="/map">지도</a>
  </nav>
  <button class="header__menu-button" aria-label="메뉴 열기" aria-expanded="false">☰</button>
</header>
```

요약하면 **시맨틱 태그는 "구조", BEM은 "이름", ARIA는 "누구나 쓸 수 있게"**를 책임지는 규칙이에요.
