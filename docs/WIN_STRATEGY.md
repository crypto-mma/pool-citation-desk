# Pool Citation Desk 1등 전략 (Long Tail · Analytics, Data & Media)

작성 2026-12-09 KST · 담당: 조정자 Item 385 작업자 · 근거 확인일 2026-12-09

## 결론 3줄

1. **지금 상태로도 1등 근거는 없다.** 2차 작업(정기 수집 workflow, 추이 차트, 조사 중심 영상) 뒤 새 독립 심사는 **상위 25%**로 봤다(1차 재심사의 10~15%보다 보수적). 이 심사관은 상위 10% 조건으로 두 가지를 꼽았다. 하나는 실제 예약 실행이 며칠 쌓인 추이, 다른 하나는 유령 가격 쪽의 새로운 발견이다. 심사관마다 편차가 있으므로 구간은 "상위 10~25%"로 적는다(§7b).
2. 데스크의 판정 규칙을 시장 전체에 적용한 **Ghost Price Census**를 만들어 공개했다. 핵심 발견은 "거래량 상위 100개 풀 중 70개가 준비금 $1K 미만인데 보고 거래량 합계는 $765.3M"이다. 모든 숫자는 영수증 붙은 원본 바이트에서 재계산되고 Solana 메인넷 볼트 잔고로 교차 확인된다. 공유 카드, X 스레드, 임베드, 브라우저 실시간 점검도 있다.
3. 남은 점수 상승분의 대부분은 시간과 JD 몫이다. cron이 12/16 전까지 약 40회차를 쌓는다. Analyst 키 신청은 **12/13 08:59 KST**, Actions secret 등록, 영상 업로드와 제출은 **12/16 08:59 KST**까지다.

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

| 항목 | 전 (독립 1차) | 후 (독립 재심사) | 근거 |
|---|---|---|---|
| Usefulness | 4 | 5 | 모더레이터와 작성자라는 실제 사용자가 있다. 다만 결론이 "CoinGecko 집계를 쓰라"여서 제품 필요성이 약해진다는 지적이 있다. 실사용자는 0명이다. |
| CoinGecko data at work | 3 | 7 | 엔드포인트 3종, 영수증 붙은 호출 107건, 데이터가 결론을 만든다. 인증 키 실측은 없다. |
| Execution | 7 | 7 | 테스트 35개 통과, 해시 107/107 일치, 재계산이 결정적이다. 정기 갱신이 없고 가짜 USDT 풀 통과 문제는 재심사 뒤 고쳤다. |
| Solana integration | 4 | 5 | 볼트 잔고 읽기는 좋지만 읽기 전용 RPC 16건이다. |
| Design & demo | 5 | 4 | 텍스트 위주이고 영상이 없다(재심사 시점). 이야기가 둘로 나뉜다. |
| 트랙 렌즈 | 3 | 5 | "70/100"은 공유할 만한 훅이다. 정확성 지적(유출 가능성, 가짜 USDT)은 재심사 뒤 반영했다. |

예상 구간: 전 = 상위 25~35%. 후 = **상위 10~15%(약 20~40위)**, 독립 재심사 판단이다. 내가 처음 매긴 "후" 점수(렌즈 7, CG 6, Solana 6)는 두 심사 모두 과대평가로 판정했다. 그래서 독립 점수로 바꿨다.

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
| 6b | 재심사 지적 반영: 평균 체결 $1M 초과 "비현실 거래량" 규칙(가짜 USDT/USDT $998M·17건 제외), "도중 유출" 가능성 명시, 브라우저·Python 규칙 일치 | +1 렌즈 | 1h | 낮음 | 아니오 | 완료 |
| 6c | 2회차 수집으로 `history` 2개 이상 | +0.5 렌즈 | 0.3h | 429 | 아니오 | 완료 (아래 운영 기록) |
| 7 | Analyst 키로 재수집 (`COINGECKO_API_KEY`) | +1 CG | 0.5h | 키 신청 마감 | **예** | 미완료 |
| 8 | 3분 영상 재녹화 (조사 중심) | +1~2 데모 | 2h | 음성·업로드 | **예** (업로드) | 완료 (2:58, 파일만. 업로드는 JD 몫) |
| 9 | 정기 수집 (GitHub Actions cron)으로 시계열 만들기. 재심사가 꼽은 "가장 큰 한 수" | +1~2 렌즈, +1 실행 | 2~3h | 공개 API 429, cron 지연 | 키 secret만 JD | 완료. 4시간마다, `GITHUB_TOKEN`만 쓰고 봇 noreply로 커밋. 수동 실행 1회 성공(§7b). |
| 9b | 추이 차트(회차별 빈 풀 거래량, 유령 풀 수) | +0.5 렌즈 | 1h | 낮음 | 아니오 | 완료 (3회차부터 표시) |
| 10 | X 빌드 인 퍼블릭 게시 | Community | 0.3h | 계정 | **예** | 미완료 |

## 5. 독립 심사 1차 (구현 전, 결론 미제공)

심사 에이전트 지적 상위 5개와 처리:

1. "트랙에 맞지 않는 제품 유형 (쓰는 도구이지 읽히는 결과물이 아님)" → 수용. 조사 페이지가 첫 결과물이 됐다.
2. "CoinGecko 데이터 역할 미미, Demo 키 미검증" → 부분 수용. CoinGecko 온체인 데이터와 집계가가 결론을 만든다. 키 경로(`COINGECKO_API_KEY` + `pro|demo`)는 구현했지만 실측은 JD 키가 와야 한다.
3. "공개 데모가 3토큰 재생" → 수용. 45개 토큰 조사와 브라우저 실시간 점검을 넣었다.
4. "대표 스크린샷의 127.0.0.1 링크" → 수용. 스크린샷을 Pages 화면으로 교체했다.
5. "공유물·차트 없음" → 수용. 카드, 스레드, 임베드, 막대 차트를 넣었다.

심사 점수(전): 유용성 4 · CG 3 · 실행 7 · Solana 4 · 디자인 5 · 렌즈 3 → 상위 25~35%.

## 6. 전략 문서 공격과 처리 (같은 심사 에이전트에 초안과 1차 구현을 보여줌)

| # | 지적 | 처리 |
|---|---|---|
| 1 | "상위 100개 거래량의 59%가 준비금 $1K 미만 풀을 지나갔다"는 실제 돈의 흐름이 아니다. 거의 빈 풀의 가격 왜곡으로 부풀려진 수치다. | **수용.** 헤드라인을 비율 대신 개수로 바꿨다. "70/100 풀이 거의 비어 있고 $765.3M의 보고 거래량은 실제 깊이의 돈일 수 없다." 페이지에 작동 원리를 설명하고 "누가 거래했는지는 증명하지 않음"을 명시했다. |
| 2 | `/pools?page=`에 정렬 파라미터가 없어서 "거래량 순위"가 검증되지 않았다. | **수용.** `sort=h24_volume_usd_desc`를 명시하고 summary에 기록했다. |
| 3 | 오더북(manifest 등)은 원래 준비금이 0이라 thin으로 세면 틀린다. | **수용.** Manifest, Phoenix, OpenBook을 제외했다. 2개가 제외 대상이었다. |
| 4 | 유령 정의가 과장됐다(적격 미달까지 포함). MOTHER와 SAMO는 데스크 예시라 선택 편향이다. | **수용.** 유령은 "24h 거래 0건 + 5% 이상 괴리"로 좁혔다. 확립 토큰 목록에서 SAMO와 MOTHER를 뺐고 선정 기준을 공개했다. |
| 5 | "CoinGecko 집계가 1% 이내"는 순환 논리다. CoinGecko가 주인공이 아니다. | **부분 수용.** CoinGecko를 "필터"로 보는 결과 두 가지를 추가했다. 하나는 "거래량 상위 토큰 중 인용 가능한 풀이 없는 21개에 CoinGecko 집계가 0건"이다. 다른 하나는 "유령 풀이 있는 토큰 3개 모두 집계가가 유동 풀과 1.3% 이내"다. 키 실측은 JD 키가 와야 하므로 미해결이다. |
| 6 | Solana 사용이 존재 확인 수준이다. | **부분 수용.** 볼트 잔고(`getTokenAccountsByOwner`)와 최신 서명(`getSignaturesForAddress`)을 추가했다. PumpSwap 볼트 디코딩과 자전거래 증명은 시간 대비 위험이 커서 보류했다. 자전거래로 단정하는 문장은 쓰지 않는다. |
| 7 | 템플릿 대시보드처럼 보이고 추이가 없다. | **부분 수용.** 원본 바이트 재계산, 브라우저와 Python 규칙 일치 테스트, 온체인 확인을 차별점으로 내세웠다. 여러 차례 수집한 결과를 비교하는 `history`를 구현했다. 실제 추가 수집은 JD 키 수령 후로 미뤘다(아래 JD 할 일). |
| 8 | 데모에 제품이 둘이라 3분이 분산된다. | **수용.** 대본을 조사 중심으로 다시 썼다(발견, 온체인 증명, 마지막 10초 데스크). |

받아들이지 않은 것: "Consumer 트랙 이동"은 출품 트랙이 조정자 결정 사항이고, 조사 결과물이 "읽히는 것"이 되어 Analytics에 맞게 됐으므로 유지한다.

추가로 스스로 확인한 정확성: 유동 기준 풀 가격을 CoinGecko 집계가와 대조했다. 기준이 잡힌 토큰 19개 중 18개가 1% 이내였고, DRIFT가 1.29%였다. 온체인으로 QRL/SOL 볼트를 직접 읽어 0.00018 SOL임을 재현했다.

## 7. 구현 후 재심사 (새 에이전트, 결론 미제공)

재심사관이 직접 확인한 것: 테스트 34/34 통과, 영수증 107/107 해시 일치, QRL/SOL $41.6M·$0.006·0.000183132 SOL이 원본 바이트와 일치.

| # | 지적 | 처리 |
|---|---|---|
| 1 | 1위 풀 `ՍЅᎠТ / ՍЅᎠТ`(유사 문자 가짜 USDT)가 거래 17건으로 $998M을 보고하는데 "인용 가능"으로 통과한다. | **수용, 수정 완료.** 평균 체결이 $1M을 넘으면 비현실 거래량으로 보고 기준 풀에서 제외한다. 페이지와 헤드라인에도 이 사례를 공개했다. 브라우저 점검과 테스트에도 같은 규칙을 넣었다. |
| 2 | "실제 깊이의 돈일 수 없다"는 단정이다. 그날 유출(rug)된 풀도 같은 데이터를 보인다. | **수용, 수정 완료.** "깊이 없이 매겨졌거나 도중에 유출됐거나, 어느 쪽이든 인용할 수치가 아니다"로 바꿨다. |
| 3 | 유령 가격은 범위를 벗어난 CLMM/DLMM 풀이라는 알려진 현상이다. CoinGecko 결과는 n=3이다. "집계를 쓰라"는 결론이 제품 필요성을 약하게 만든다. | **부분 수용.** 표본 수를 페이지에 그대로 보여 준다. 메시지는 "어떤 수치를 인용하면 안 되는가를 매번 확인하는 도구"로 유지한다. 수집 횟수를 늘리는 것은 JD의 Actions 승인 사항으로 남겼다. |
| 4 | 스냅샷 1회, 자동화 없음, "임베드가 계속 갱신" 표현은 거짓이다. | **수용.** 2회차 수집으로 `history`를 만들었다. 대본은 "새 조사 회차가 발행되면 갱신"으로 고쳤다. cron은 JD 승인이 필요하다. |
| 5 | 정체성이 둘로 나뉜다. 영상이 없다. 시각물이 약하다. Solana는 읽기 전용이다. | **부분 수용.** README 첫 화면과 스크린샷을 조사 중심으로 바꿨다. 영상은 JD 몫이다. 지갑, Blink, 프로그램 기능은 PocketPulse와 겹칠 위험이 있고 이 트랙의 핵심이 아니라서 넣지 않았다. |

재심사 뒤 수정(1, 2, 4)은 아직 재채점하지 않았다. 지적된 정확성 결함을 없앤 것이므로 렌즈 점수는 5보다 올라야 하지만, 근거 없이 숫자를 올리지 않는다.

## 7b. 2차 작업 후 독립 재심사 (새 에이전트, 결론 미제공, 2026-12-09)

**2차 작업 내용.**
- `.github/workflows/census.yml`: cron `23 */4 * * *`와 수동 실행을 지원한다. 권한은 `GITHUB_TOKEN`(contents·pages write)뿐이다. `COINGECKO_API_KEY` secret은 있으면 쓰고, 로그와 커밋에는 남기지 않는다(실행 로그에서 빈 값 확인).
- 공급자 실패(상위 5쪽 중 하나라도 실패, 행 100개 미만, 실패율 15% 초과)는 **아무것도 발행하지 않고** `static/census/skipped.json`에 기록한다.
- 수동 실행 [48296993934](https://github.com/f-lab-jd/pool-citation-desk/actions/runs/48296993934)는 23분 걸려 성공했다. 결과물:
  - `github-actions[bot]` 커밋 2f60dc2(3회차 `20261209T115956Z`)
  - gh-pages 재발행
- 비로그인 확인: 공개 `latest.json`의 history는 3개다. census.html의 "Run by run" 차트에 막대 3개가 그려지는 것도 봤다. 임베드는 매번 `latest.json`을 no-cache로 읽으므로 "새 회차가 발행되면 갱신"이 실제 동작과 같다. 그래서 그 표현을 README와 영상에 되살렸다.
- 영상: `census-video/ghost-price-census-en.mp4`, 2:58, 1920×1080, Kokoro 로컬 TTS(af_sarah), 영어 자막을 화면에 새기고 .srt도 따로 만들었다. 요강과 해커선 페이지에 AI 음성 금지 조항은 없다(12/09 재확인). 업로드하지 않았다.

**심사관이 직접 확인한 것.**
- replay를 다시 돌린 결과가 `latest.json`과 바이트 단위로 같았고, 테스트도 모두 통과했다.
- QRL/SOL 볼트 120001 lamports를 원본에서 확인했다.
- 빈 풀 73개, $755.40M을 원본에서 다시 계산해 맞췄다.
- DRIFT 147×를 원본에서 확인했다.

| 항목 | 1차 재심사(§7) | 2차 재심사 | 근거 요약 |
|---|---|---|---|
| Usefulness | 5 | 6 | 실제 필요는 있다. 다만 알림·관심 목록이 없어 수동 습관에 머문다(알림은 PocketPulse와 겹쳐 넣지 않음). |
| CoinGecko data at work | 7 | 8 | 엔드포인트 3종을 쓴다. "CoinGecko는 0/20만 가격을 낸다"는 각도가 좋다는 평가. |
| Execution | 7 | 8 | 원본 저장, 결정적 replay, 발행 게이트, 테스트. |
| Solana integration | 5 | 7 | 계정, 볼트, 서명 읽기로 교차 확인한다. 읽기 전용이다. |
| Design & demo | 4 | 5 | 페이지 글이 빽빽하다. 영상은 스크롤 위주다. |
| 트랙 렌즈 | 5 | 6 | "73/100, $755M"은 공유할 만하다. 유령 가격은 예상 가능한 결과라는 평가. |

예상 구간: **상위 25%**(심사관). 상위 10% 조건은 둘이다. 하나는 예약 실행이 며칠 쌓인 추이, 다른 하나는 429 오집계 수정과 과장 제거다.

| # | 지적 | 처리 |
|---|---|---|
| 1 | HTTP 429로 못 읽은 토큰 1개가 "인용 불가"로 집계됐다(21/25). | **수용, 수정 완료.** 이제 `unmeasured`로 분류해 비율에서 뺀다. 3회차는 **20/24**이고 "1개는 읽지 못해 제외"라고 밝힌다. 테스트도 추가했다(39개 통과). |
| 2 | 예약 실행이 한 번도 돌지 않았는데 영상과 페이지는 "4시간마다 돈다"고 말한다. | **수용.** 문구를 "4시간마다 실행되도록 예약된 작업"으로 바꿨다. README에는 1~2회차는 수동, 3회차는 workflow 수동 실행이라고 밝혔다. 12:23 UTC 예약 실행은 13:00 UTC까지 발생하지 않았다. GitHub의 새 예약 지연으로 보이지만 미확인이다. |
| 3 | 볼트 잔고에 계정 조회 slot을 붙였다(볼트 조회 slot은 479,394,543). | **수용, 수정 완료.** 볼트 조회 자체의 slot(`vaultSlot`)을 쓴다. 헤드라인과 X 스레드에 반영했다. |
| 4 | 영상이 추정("스왑이 가격을 튀게 해 수백만이 된다")을 사실처럼 말한다. "CoinGecko 필터가 이미 뺀다"는 의도를 읽어 넣은 것이다. | **수용, 영상 재제작.** "깊이 없이 매겨졌거나 그날 유출됐거나, 어느 쪽이든 인용할 수치가 아니다", "CoinGecko는 이 중 어느 것도 집계 가격을 내지 않는다"로 바꿨다. |
| 5 | 문서 숫자가 낡았다($998M, "~8분"). 영상이 데스크를 보여주지 않는다. | **수용.** 문서 숫자를 갱신했다. 영상 끝에 데스크 판정 화면을 3.5초 넣었다. |
| 6 | 3회차 중 둘이 20분 간격이라 추이가 잡음 수준이다. 유령 가격 쪽에 새 발견이 없다. | **미해결.** 추이는 cron이 쌓는다(12/16까지 약 40회). 유령 가격의 새 각도(어느 표시처가 이 가격을 노출하는지 등)는 범위가 커서 이번에 넣지 않았다. |

수정(1~5)은 아직 재채점하지 않았다. 근거 없이 숫자를 올리지 않는다.

## 8. JD가 직접 할 일 (KST)

| 마감 | 할 일 |
|---|---|
| **12/13 (일) 08:59 KST** | CoinGecko 무료 Analyst 키 신청 폼 제출(요강 "How to get started"). 키를 받으면 로컬에서만 `COINGECKO_API_KEY=… COINGECKO_API_PLAN=pro python3 census/capture.py`로 재수집한다. 키는 커밋하지 않는다. |
| 키 받은 뒤 바로 | 저장소 Settings → Secrets and variables → Actions에 `COINGECKO_API_KEY` 등록. Analyst/Pro면 그대로 두고, Demo 키면 Variables에 `COINGECKO_API_PLAN=demo`를 추가한다. 다음 cron부터 자동으로 쓴다. |
| 12/10 KST 중 | Actions 탭에서 `schedule` 실행이 생겼는지 확인. 하루가 지나도 없으면 workflow 파일을 다시 저장하거나 수동 실행으로 회차를 쌓는다. |
| 12/14 KST까지 | 영상 `/Users/supersw/orca/workspaces/pool-citation-desk/census-video/ghost-price-census-en.mp4`(2:58, 자막 .srt 동봉)를 직접 보고 공개 업로드. 마감 직전 회차로 다시 만들려면 `census-video/tools/make.sh`를 실행한다(약 5분). |
| 12/14 KST까지 | X에 카드 PNG와 스레드 게시(@coingecko_api, @superteam 태그). 선택이지만 요강이 권장한다. |
| **12/16 (수) 08:59 KST** | Superteam Earn 프로필 생성과 본인 계정 제출(`docs/SUBMISSION.md` 문안 사용). |

## 9. 남은 위험

- 수치는 회차마다 바뀐다(현재 3회차, cron이 계속 쌓는다). 거래량 상위 풀은 시간마다 바뀐다. 마감 직전에 재수집하면 숫자가 달라진다(페이지는 자동으로 반영된다).
- "준비금이 거의 없는 풀의 대량 거래량"은 데이터 공급자의 계산 문제일 가능성도 있다. 그래서 온체인 볼트 잔고로 확인했고 "워시 트레이딩"이라고 단정하지 않는다.
- 같은 "유동성 착시" 서사의 경쟁작(solpulse-atlas)이 있다. 차별점은 재검증 가능성과 온체인 확인이다. 심사위원이 이 차이를 볼지는 미확인이다.
- 인증 CoinGecko 키 실측이 없으면 "CoinGecko API 사용" 항목이 경쟁작(firgisotya)보다 약하다.
- PocketPulse와 겹치는 기능은 없다(지갑 PnL, 알림, 서명이 없다). 다만 "토큰 위험" 표현은 피했다.
- 유령 가격 대부분은 범위를 벗어난 집중 유동성(CLMM/DLMM) 풀이다. 업계에 알려진 현상이라 "원본성" 점수가 제한될 수 있다. 원본성의 중심은 거의 빈 풀의 거래량 쪽에 둔다.
- 예약 실행이 아직 한 번도 발생하지 않았다(13:00 UTC 기준). 계속 안 돌면 추이가 3회차에 머문다.
- 봇이 4시간마다 main과 gh-pages에 커밋한다. 공개 API 429로 회차가 건너뛰어질 수 있다(기록은 남는다).
- 영상 음성은 합성 음성(Kokoro)이다. 규정 금지는 없지만 심사위원 취향은 미확인이다.
