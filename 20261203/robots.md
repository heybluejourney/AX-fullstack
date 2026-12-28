# 크롤링 시 robots.txt란?

## 질문

크롤링 시 **robots.txt**란 무엇이며, 그 역할은 무엇이고 어떻게 사용하나요?

---

## 답변

### 1. robots.txt란?

**robots.txt**는 웹사이트의 루트 디렉터리에 두는 텍스트 파일로, 웹 크롤러(검색 엔진 봇 등)에게 **어떤 페이지를 크롤링(수집)하고 어떤 페이지를 수집하지 말아야 하는지** 알려주는 파일입니다.

- **정의**: `Robots Exclusion Protocol`에 기초한 간단한 텍스트 파일
- **위치**: 웹사이트의 최상위 경로, 예: `https://example.com/robots.txt`
- **대상**: 구글봇(Googlebot), 빙봇(Bingbot) 등 검색 엔진 크롤러 및 일부 웹 스크래퍼

---

### 2. robots.txt의 역할

| 역할 | 설명 |
|------|------|
| **크롤링 제어** | 검색 엔진 봇이 특정 디렉터리나 파일을 방문하지 않도록 요청 |
| **서버 부하 경감** | 불필요한 페이지(관리자 페이지, 중복 콘텐츠 등)의 수집을 줄여 서버 트래픽 감소 |
| **인덱스 방지 보조** | 검색 결과에 노출되지 않기를 원하는 페이지를 크롤링 대상에서 제외 (단, 절대적인 보장은 아님) |
| **사이트맵 안내** | `Sitemap:` 지시어를 통해 XML 사이맵 위치를 크롤러에 알림 |

> **중요**: robots.txt는 **보안 수단이 아닙니다**. 민감한 정보가 있는 페이지를 숨기기 위해 사용해서는 안 되며, 악성 봇은 이 파일을 무시할 수도 있습니다.

---

### 3. robots.txt 사용 방법 (기본 문법)

```text
User-agent: *
Disallow: /admin/
Disallow: /private/
Allow: /admin/public/

Sitemap: https://example.com/sitemap.xml
```

#### 주요 지시어

| 지시어 | 의미 | 예시 |
|--------|------|------|
| `User-agent` | 규칙을 적용할 크롤러 이름 지정 | `User-agent: Googlebot` |
| `*` | 모든 크롤러를 의미 | `User-agent: *` |
| `Disallow` | 크롤링을 금지할 경로 | `Disallow: /tmp/` |
| `Allow` | `Disallow` 내에서 예외적으로 허용할 경로 | `Allow: /tmp/public/` |
| `Sitemap` | 사이맵 파일 위치 | `Sitemap: https://example.com/sitemap.xml` |

#### 구체적인 예시

**예시 1: 모든 봇이 전체 사이트를 크롤링하도록 허용**
```text
User-agent: *
Disallow:
```

**예시 2: 모든 봇이 `/admin/`과 `/private/` 디렉터리는 크롤링하지 못하도록 차단**
```text
User-agent: *
Disallow: /admin/
Disallow: /private/
```

**예시 3: 특정 봇만 차단 (예: 악성 봇 차단 시도)**
```text
User-agent: BadBot
Disallow: /
```

**예시 4: 사이맵 위치 추가**
```text
User-agent: *
Disallow: /cgi-bin/
Disallow: /tmp/
Sitemap: https://example.com/sitemap.xml
```

---

### 4. 사용 시 주의사항

1. **반드시 루트에 위치해야 함**: `example.com/robots.txt` 경로에서 접근 가능해야 합니다.
2. **대소문자 구분**: 경로는 대소문자를 구분합니다 (`/Admin`과 `/admin`은 다름).
3. **모든 봇이 준수하지 않음**: 구글, 빙 같은 주요 검색 엔진은 일반적으로 지키지만, 악성 스크래퍼는 무시할 수 있습니다.
4. **검색 결과 노출 차단 ≠ robots.txt**: 페이지를 검색 결과에서 완전히 빼고 싶다면 `noindex` 메타 태그나 HTTP 헤더를 함께 사용해야 합니다.
5. **크롤 예산 관리**: 중요한 페이지를 우선 크롤링하게 하려면 불필요한 경로를 `Disallow`로 막는 것이 도움이 됩니다.

---

### 5. 확인 방법

브라우저에서 `https://여러분사이트.com/robots.txt`에 접속해 보면 현재 사이트의 robots.txt 설정을 직접 확인할 수 있습니다.

구글 검색 콘솔(Google Search Console)의 **robots.txt 테스터** 도구를 사용하면 구글봇이 해당 파일을 어떻게 해석하는지도 확인할 수 있습니다.

---

> 특정 언어나 프레임워크에서 robots.txt 파일을 자동 생성하거나 동적으로 관리하고 싶다면, 사용 환경(예: Node.js, Python, Django, React 등)을 알려주시면 구체적인 코드 예시도 도와드릴 수 있습니다.