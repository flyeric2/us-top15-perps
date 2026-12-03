# 미국 시총 TOP 20 · 바이낸스 선물 실시간 시세

미국 시가총액 상위 20개 기업의 **바이낸스 선물(TradFi Perps)** 실시간 시세를 한 화면에서 보는 정적 대시보드입니다.

- **실시간 스트리밍**: Binance Futures WebSocket (`wss://fstream.binance.com/market/stream`)
  ※ 2026-04-23 이후 선물 WebSocket이 `/public` · `/market` · `/private` 로 분리되었습니다. 일반 시세(`@ticker`)는 `/market` 경로에서만 전달되며, 예전 `/stream` 경로는 연결은 되지만 데이터가 오지 않습니다.
- **초기 로드**: Binance Futures REST 24시간 티커 (`/fapi/v1/ticker/24hr`)
- **미니 주가 그래프**: 종목마다 최근 24시간 종가 추이를 SVG 스파크라인으로 표시 (`/fapi/v1/klines` 30분봉 × 48개). 24시간 등락률 부호에 따라 초록/빨강으로 그려지고, 하단 그라데이션과 시작가 점선 기준선, 마지막 점 강조가 들어갑니다. 데스크톱에서는 별도 열, 모바일 카드에서는 가로 전체 폭으로 표시되며, 마우스를 올리면 그 시점의 시각·가격이 뜹니다.
- **미니 그래프 갱신**: WebSocket 체결가가 그래프 마지막 점에 바로 반영되고, klines는 6분마다(수동 새로고침 시에도) 다시 받아옵니다.
- **표시 항목**: 회사명·티커(순위 열과 이니셜 아이콘 없이 이름만), 시가총액, 현재가(USDT), 24시간 등락률, 24시간 추이, 24시간 고가·저가 범위, 24시간 거래대금
- **기능**: 정렬(시총순 / 상승률 / 하락률 / 거래대금), 수동 새로고침, 연결 상태 표시와 자동 재연결, 가격 변동 하이라이트
- **안정성**: 스트림이 15초 이상 조용하면 REST 폴링으로 자동 대체하고, 30초 이상이면 재연결합니다.
- **종목 클릭** 시 해당 종목의 바이낸스 선물 페이지로 이동합니다.

## 대상 종목 (2026-12-03 시총 순위 기준)

시가총액은 2026-12-03 CompaniesMarketCap · LargestCapCompanies · StockAnalysis 교차 확인값(미국 기업 기준, TSMC·삼성전자 등 해외 기업 제외).
미국 시총 20위 안에 들지만 바이낸스 선물에 상장되지 않은 **마스터카드(MA)**는 제외하고, 차순위 상장 종목인 **애브비(ABBV, 미국 21위)**로 20개를 채웠습니다.

| 순위 | 종목 | 심볼 | 시가총액 |
|---:|---|---|---:|
| 1 | 애플 (Apple) | `AAPLUSDT` | $5.02T |
| 2 | 엔비디아 (NVIDIA) | `NVDAUSDT` | $3.65T |
| 3 | 알파벳 (Alphabet) | `GOOGLUSDT` | $3.55T |
| 4 | 마이크로소프트 (Microsoft) | `MSFTUSDT` | $3.47T |
| 5 | 아마존 (Amazon) | `AMZNUSDT` | $2.81T |
| 6 | 스페이스X (SpaceX) | `SPCXUSDT` | $1.91T |
| 7 | 테슬라 (Tesla) | `TSLAUSDT` | $1.69T |
| 8 | 브로드컴 (Broadcom) | `AVGOUSDT` | $1.64T |
| 9 | 메타 (Meta) | `METAUSDT` | $1.63T |
| 10 | 앤트로픽 (Anthropic) | `ANTUSDT` | $1.63T |
| 11 | 일라이 릴리 (Eli Lilly) | `LLYUSDT` | $1.23T |
| 12 | 버크셔 해서웨이 (Berkshire Hathaway) | `BRKBUSDT` | $1.21T |
| 13 | 월마트 (Walmart) | `WMTUSDT` | $996B |
| 14 | 마이크론 (Micron) | `MUUSDT` | $872B |
| 15 | JP모건 체이스 (JPMorgan Chase) | `JPMUSDT` | $853B |
| 16 | AMD | `AMDUSDT` | $811B |
| 17 | 비자 (Visa) | `VUSDT` | $802B |
| 18 | 엑슨모빌 (ExxonMobil) | `XOMUSDT` | $660B |
| 19 | 존슨앤드존슨 (Johnson & Johnson) | `JNJUSDT` | $633B |
| 20 | 애브비 (AbbVie) | `ABBVUSDT` | $502B |

## 구조

```
index.html   # 단일 파일 (HTML + CSS + JS, 외부 의존성 없음)
README.md
```

`index.html` 하나만 있으면 어디서든 열립니다. 별도 빌드 과정이 없습니다.

## 실행

로컬에서 바로 열거나, 아무 정적 호스팅에 올리면 됩니다.

```
python3 -m http.server 8000   # http://localhost:8000
```

> 바이낸스 API는 일부 지역(예: 미국 등)에서 HTTP 451로 차단됩니다. 한국 등 허용 지역에서 열어야 시세가 표시됩니다.

## 주의

가격은 USDT 마진 선물 기준이며 24시간 거래됩니다. 정보 제공 목적이며 투자 권유가 아닙니다.
