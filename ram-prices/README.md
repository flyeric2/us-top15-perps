# 램 가격 주간 추적 (ram-prices)

DDR5·DDR4·GDDR6·DDR5 모듈 현물가 주간 평균과 HBM·LPDDR·NAND 지표를 보여주는 대시보드.
허브(증시·투자 그룹)에서 연결된다.

## 데이터

- `data.json` — 페이지가 읽는 유일한 데이터 파일
  - `weekly`: DDRWatcher 주간 브리프(DRAMeXchange 현물 세션 평균) 자동 수집
  - `monthly`: 2026년 월말 현물가 (수동, ZX Capital 정리)
  - `contract`: DDR5/DDR4 계약가 (수동, DRAMeXchange 월간 발표)
  - `segments`: HBM·LPDDR·GDDR·NAND 대표 지표 (수동, 출처·기준일 포함)

## 주간 자동 갱신

```bash
python3 ram-prices/update_ram_prices.py          # 최근 6주 수집·병합
python3 ram-prices/update_ram_prices.py --push   # 병합 + 커밋/푸시
```

- DDRWatcher 브리프 URL 패턴 `https://ddrwatcher.com/briefs/week-YYYY-WW`를 파싱한다.
- 브리프는 보통 주말~월요일에 갱신되므로 **월요일 아침 실행**이 적합하다.
- 맥미니 launchd `com.eric.ram-prices` 등록 완료(2027-01-02): 매주 월요일 07:05에
  `git pull --ff-only && python3 ram-prices/update_ram_prices.py --push` 실행.
  로그: 맥미니 `/tmp/ram-prices.log`

## 수동 갱신 절차 (계약가·세그먼트)

1. DRAMeXchange 계약가 발표(월초)나 TrendForce 전망이 나오면 `data.json`의
   `contract` / `segments` 값을 출처·기준일과 함께 수정한다.
2. 확인되지 않은 가격은 지어내지 말고 "미확인"으로 표시한다.
3. `updated_at`을 갱신하고 커밋·푸시한다.
