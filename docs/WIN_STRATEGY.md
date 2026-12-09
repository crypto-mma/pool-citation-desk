# Pool Citation Desk 1등 전략 (Long Tail · Analytics, Data & Media)

작성 2026-12-09 KST · 담당: 조정자 Item 385 작업자 · 근거 확인일 2026-12-09

## 결론 3줄

1. 기존 작품(검증 데스크)은 결함 없는 도구지만 이 트랙의 핵심 잣대("원본 인사이트, 정확성, 공유될 만한가")에 답하는 결과물이 없었다. 독립 심사 예상은 280개 중 상위 25~35%로 상금권 밖이었다.
2. 같은 판정 규칙을 시장 전체에 돌린 **Ghost Price Census**(유령 가격 조사)를 추가했다. 모든 숫자는 영수증이 붙은 원본 응답에서 다시 계산되고, Solana 메인넷 계정·볼트 잔고로 교차 확인된다. 공유 카드(PNG), X 스레드, 임베드, 브라우저 실시간 점검도 넣었다.
3. 1등을 장담할 근거는 없다. 구현 후 재심사는 아래 "재심사"에 적었다. 남은 최대 변수는 JD 몫이다. Analyst 키 신청은 12/13 08:59 KST까지, 3분 영상 재녹화, 제출은 12/16 08:59 KST까지 해야 한다.

## 1. 공식 요강 (원문 인용)

출처: https://superteam.fun/earn/listing/long-tail-analytics-data-and-media-with-coingecko-data (공개 API `earn.superteam.fun/api/listings/details/<slug>`로 2026-12-09 확인)

- 마감: `2026-12-15T23:59:59Z` = **2026-12-16 08:59:59 KST**. 발표: `2026-12-22T12:00Z` = **12/22 21:00 KST**.
- 상금: "1st place: $3,000 USDC + 1-year Coingecko API Lite plan", 2위 $2,000, 3위 $1,250. 4·5위는 Analyst 플랜만 받고 현금은 없다. "Places can go unawarded."
- 트랙 정의: "Turn market data into something people read, watch and share … **The bar is insight. Show what the numbers mean, not just the numbers.**"
- 트랙 판별: "If people mainly read what it produces, enter Analytics. If they mainly use it to do something, enter Consumer."
- FAQ: "Can I submit a report or video? Submit the tool that makes it, such as a dashboard or generator, with sample output. A one-off article doesn't count."

| 심사 항목 (원문) | 배점 |
|---|---|
| Usefulness: a real problem for a specific user. Would someone use it next week? | 미공개 (가중치 표기 없음) |
| Coingecko data at work: the data drives the product, and it's used well. | 미공개 |
| Execution: it works end to end, and a judge can run it from the README. | 미공개 |
| Solana integration: meaningful use of Solana: onchain data, wallets, payments, programs, Actions or Blinks. | 미공개 |
| Design and demo: clear UX and a clear 3-minute story. | 미공개 |
| **This track's lens: is the insight original and accurate, and would people share it?** | 트랙 렌즈 |

실격·제외: "Projects must be built during the hackathon. An existing project may enter only with a new, clearly separate feature built from 1 Dec", "One project, one track", "Never commit API keys. Leaked keys or fabricated results take an entry out of the running", "Projects that mention Coingecko but don't use the API in a meaningful way", "A template, starter or Builder Kit recipe with a new skin".
제출 필드: GitHub 저장소, 3분 이내 공개 영상(YouTube/Loom/X), 프로젝트명과 한 줄 소개, CoinGecko API 역할, Solana 사용 방식, 팀원 X 핸들, 피드백(선택).
README 필수: 설치 단계, `.env.example`, "How Coingecko API is used", "How Solana is used", 스크린샷 2~4장, (기존 프로젝트면) 12/1 이후 만든 것.
무료 Analyst 키: "Fill in the access form by **12 Dec, 23:59 UTC**" = **12/13 08:59 KST**.

## 2. 과거 수상작과 현재 경쟁작

같은 시리즈(Long Tail)는 이번이 첫 회라 수상작이 없다. **대체로** CoinGecko 자체 주최 대회인 MCP Hackathon 2025(7/15~8/15, 9/3 발표) 수상작을 조사했다. 출처는 https://www.coingecko.com/learn/mcp-hackathon-winners-2025 이다. 그 대회의 심사 기준은 "Innovation / Usefulness / Community Love"였다. 개별 심사평은 공개되지 않았다(미확인).

| 수상작 | 부문 | 무엇 | 뽑힌 이유로 보이는 점 (추정, 심사평 없음) |
|---|---|---|---|
| Ask Siri About Crypto | Most Innovative | 음성으로 묻는 시세 앱 | 즉시 이해되는 새 인터페이스 |
| Crypto Trading Simulator | Most Useful | 가상 $1,000 모의 거래 | 초보자의 실제 문제 |
| GeckoPilot | Community Love | AI 분석가 | 커뮤니티 투표 |
| Crypto Weather Forecast Extension | Other | 시장을 날씨 위젯으로 표현 | 한눈에 보이는 시각 은유 |
| Blotchain | Other | 체인 유동성 흐름 애니메이션 | 시각적 공유성 |
| Cryptomap | Other | 국가를 시총 크기 티커로 지도화 | 시각적 공유성 |
| CoinCub / CoinGenie | Other | 텔레그램 봇 / X 자동응답 | 배포 채널 |

패턴: 한 화면에 이해되는 시각물, 한 문장 은유, 공유 채널. 증거 영수증 같은 엄밀성으로 이긴 사례는 없었다.

**현재 경쟁작**: Superteam 공개 API 기준 2026-12-09 제출 수는 Analytics **280**, AI Agents 313, Consumer 203, Seeker 73이다. 제출물 자체는 발표 전까지 비공개라 GitHub 공개 저장소로 확인했다.

| 저장소 | 트랙 | 핵심 | 위협도 |
|---|---|---|---|
| dicdoker-rgb/solpulse-atlas | Analytics | FDV 대비 빠져나갈 수 있는 유동성 연구, 섹터 로테이션, iframe 임베드, PNG 카드, X 스레드 | 높음 (같은 "유동성 착시" 서사) |
| teylerboal-dev/tailatlas | Analytics | 유동성 분포 히스토그램, DEX 점유율, 1200×675 카드, X 스레드, EN/中 | 높음 |
| zhouc099/solpulse-digest | Analytics | 로테이션과 런치패드 생존, 뉴스레터 md, 임베드 | 중간 |
| kauqi418-blip/longtail-analytics | Analytics | xStocks DEX 가격과 집계가 스프레드, Phantom 연결 | 중간 |
| firgisotya/solana-pool-evidence | Analytics | CoinGecko 트렌딩 풀과 Solana finalized 계정 대조, Analyst 키 실사용, Netlify | 중간 (같은 "근거" 포지션) |
| inunanba/receipts-solana-token-memo | (AI 추정) | 숫자마다 영수증 붙은 토큰 메모 | 근거 포지션 경쟁 |

경쟁작 다수는 템플릿화된 대시보드다(같은 작성자가 여러 저장소를 냈다). "실시간 + 카드 + 스레드" 조합만으로는 차별화가 안 된다. **원본 데이터로 재검증되는 단 하나의 놀라운 숫자**가 차별점이 될 수 있다.

심사위원과 스폰서가 강조한 점: 요강의 "The bar is insight", "would people share it?", "Build in public … tag @coingecko_api and @superteam". AMA와 워크숍 발언은 미확인이다.

## 3. 냉정한 자기 채점

**왜 1등이 아닌가 (변경 전).** 이 트랙은 사람들이 읽고 공유하는 인사이트를 요구한다. 기존 작품은 모더레이터가 *쓰는* 검증 도구였다. 공개 데모는 저장된 4건의 재생이었다. CoinGecko 브랜드 API는 참고가 1줄뿐이었고 Demo 키 경로는 성공이 측정된 적이 없었다. Solana 사용은 주소·서명 형식 검사와 Explorer 링크에 그쳤다. 화면에는 차트도 공유물도 없었다. 대표 스크린샷에는 `127.0.0.1` 링크가 노출됐다.

| 항목 | 전 | 후 | 근거 (후) |
|---|---|---|---|
| Usefulness | 4 | 6 | 모더레이터, 작성자, 봇 운영자가 "어떤 가격·거래량을 인용하면 안 되는가"를 시장 단위로 확인한다. 실사용자 검증은 여전히 0명이다. |
| CoinGecko data at work | 3 | 6 | 수집 96건의 핵심은 CoinGecko 온체인 데이터와 `/simple/token_price`다. 집계가와 풀 가격의 대조가 결론에 들어간다. 인증 키 실측은 아직 없다(JD 키 수령 후 +1 가능). |
| Execution | 7 | 8 | 표준 라이브러리만 쓴다. 원본 바이트로 재계산을 검증하는 테스트가 있고, 브라우저와 Python 규칙이 같은지 테스트한다. Pages 배포. |
| Solana integration | 4 | 6 | 표시된 풀마다 `getMultipleAccounts`(finalized)로 존재 여부와 소유 프로그램을 읽는다. SOL 페어 저유동성 풀은 `getTokenAccountsByOwner`로 볼트 잔고를 읽는다. |
| Design & demo | 5 | 6 | 큰 헤드라인 수치, 막대 차트 2개, 카드와 스레드, 임베드. 영상은 재녹화가 필요하다(JD). |
| 트랙 렌즈 | 3 | 7 | "상위 100개 풀 거래량의 상당 부분이 준비금 $1K 미만 풀에서 발생" 같은 수치를 온체인 볼트 잔고로 확인할 수 있다. |

예상 구간: 전 = 상위 25~35%(독립 심사). 후 = 내부 추정 상위 5~10%. 재심사 결과는 7절에 있다.

## 4. 전략 선택

| 안 | 내용 | 판단 |
|---|---|---|
| A. 다듬기 | 데스크 UX, 스크린샷, 영상 손질 | 버림. 트랙 렌즈에 답하지 못해 천장이 낮다. |
| B. 트랙 변경 (Consumer) | 도구 성격에 맞는 트랙으로 이동 | 버림. 출품 트랙은 조정자가 정했고 Consumer 경쟁(203)도 강하다. 결정은 JD 몫으로 남긴다. |
| **C. 결정적 기능: 시장 단위 조사** | 데스크의 판정 규칙을 상위 풀과 토큰 45개에 적용해 "인용하면 안 되는 가격·거래량" 지수를 발행한다. 영수증과 온체인 교차 확인을 유지한다. | **채택.** 기존 강점(근거·정확성)을 트랙 렌즈(인사이트·공유)로 바꾼다. |
| D. 서사 재구성만 | 영상과 README를 인사이트 중심으로 재작성 | C에 포함. 단독으로는 보여줄 데이터가 없다. |

업그레이드 표 (시간당 점수 상승 순)

| # | 업그레이드 | 기대 상승 | 시간 | 위험 | JD 필요 | 상태 |
|---|---|---|---|---|---|---|
| 1 | 시장 조사 수집·재계산 (`census/`) | +3 렌즈, +2 CG | 3h | 공개 API 429 | 아니오 | 완료 |
| 2 | 조사 페이지 (헤드라인, 차트, 표) | +1 디자인 | 2h | 낮음 | 아니오 | 완료 |
| 3 | 온체인 계정·볼트 확인 | +2 Solana | 1h | 공용 RPC 제한 | 아니오 | 완료 |
| 4 | 공유 카드 PNG, X 스레드, 임베드 | +1 렌즈 | 1h | 낮음 | 아니오 | 완료 |
| 5 | 브라우저 실시간 민트 점검 | +1 유용성 | 1h | CORS·429 | 아니오 | 완료 |
| 6 | README, 스크린샷 교체 (루프백 링크 제거) | +1 실행 | 1h | 낮음 | 아니오 | 완료 |
| 7 | Analyst 키로 재수집 (`COINGECKO_API_KEY`) | +1 CG | 0.5h | 키 신청 마감 | **예** | 미완료 |
| 8 | 3분 영상 재녹화 (조사 중심) | +1~2 데모 | 2h | 음성·업로드 | **예** (업로드) | 대본만 완료 |
| 9 | 정기 수집 (GitHub Actions cron)으로 추이 만들기 | +1 렌즈 | 2h | 커밋 소음, 저장소 비대 | 아니오 | 미완료 (마감 전 2~3회 수동 수집으로 대체 권장) |
| 10 | X 빌드 인 퍼블릭 게시 | Community | 0.3h | 계정 | **예** | 미완료 |

## 5. 독립 심사 1차 (구현 전, 결론 미제공)

심사 에이전트 지적 상위 5개와 처리:

1. "트랙에 맞지 않는 제품 유형 (쓰는 도구이지 읽히는 결과물이 아님)" → 수용. 조사 페이지가 첫 결과물이 됐다.
2. "CoinGecko 데이터 역할 미미, Demo 키 미검증" → 부분 수용. CoinGecko 온체인 데이터와 집계가가 결론을 만든다. 키 경로(`COINGECKO_API_KEY` + `pro|demo`)는 구현했지만 실측은 JD 키가 와야 한다.
3. "공개 데모가 3토큰 재생" → 수용. 45개 토큰 조사와 브라우저 실시간 점검을 넣었다.
4. "대표 스크린샷의 127.0.0.1 링크" → 수용. 스크린샷을 Pages 화면으로 교체했다.
5. "공유물·차트 없음" → 수용. 카드, 스레드, 임베드, 막대 차트를 넣었다.

심사 점수(전): 유용성 4 · CG 3 · 실행 7 · Solana 4 · 디자인 5 · 렌즈 3 → 상위 25~35%.

## 6. 전략 문서 공격과 처리

(아래 7절에 이어서 기록)

## 7. 구현 후 재심사

(재심사 후 기록)

## 8. JD가 직접 할 일 (KST)

| 마감 | 할 일 |
|---|---|
| **12/13 (일) 08:59 KST** | CoinGecko 무료 Analyst 키 신청 폼 제출(요강 "How to get started"). 키를 받으면 로컬에서만 `COINGECKO_API_KEY=… COINGECKO_API_PLAN=pro python3 census/capture.py`로 재수집한다. 키는 커밋하지 않는다. |
| 12/14 KST까지 | 조사 중심 3분 영상 녹화와 공개 업로드(`docs/DEMO_SCRIPT.md`). 기존 83초 영상이 이미 공개돼 있으면 링크만 확인하고 새 영상으로 교체한다. |
| 12/14 KST까지 | X에 카드 PNG와 스레드 게시(@coingecko_api, @superteam 태그). 선택이지만 요강이 권장한다. |
| **12/16 (수) 08:59 KST** | Superteam Earn 프로필 생성과 본인 계정 제출(`docs/SUBMISSION.md` 문안 사용). |

## 9. 남은 위험

- 수치는 한 시점 스냅샷이다. 거래량 상위 풀은 시간마다 바뀐다. 마감 직전에 재수집하면 숫자가 달라진다(페이지는 자동으로 반영된다).
- "준비금이 거의 없는 풀의 대량 거래량"은 데이터 공급자의 계산 문제일 가능성도 있다. 그래서 온체인 볼트 잔고로 확인했고 "워시 트레이딩"이라고 단정하지 않는다.
- 같은 "유동성 착시" 서사의 경쟁작(solpulse-atlas)이 있다. 차별점은 재검증 가능성과 온체인 확인이다. 심사위원이 이 차이를 볼지는 미확인이다.
- 인증 CoinGecko 키 실측이 없으면 "CoinGecko API 사용" 항목이 경쟁작(firgisotya)보다 약하다.
- PocketPulse와 겹치는 기능은 없다(지갑 PnL, 알림, 서명이 없다). 다만 "토큰 위험" 표현은 피했다.
