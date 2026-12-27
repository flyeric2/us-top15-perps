# 삼성전자·SK하이닉스 추적 대시보드

- 페이지: `index.html` (data.json을 읽어 렌더링)
- 데이터: `data.json` (공개 데이터만, 개인 보유정보 금지)
- 갱신 스크립트: 저장소 루트 `update_semicon_tracker.py`

## 자동 갱신 (주가·외국인 보유율)

맥미니에서 실행:

```bash
cd ~/us-top15-perps && python3 update_semicon_tracker.py
```

- 네이버페이 증권 종목 통합 JSON에서 삼성전자(005930)·SK하이닉스(000660)의
  종가·등락·외국인 보유율과 기준일을 수집합니다.
- 수집·검증에 실패하면 기존 `data.json`을 건드리지 않고 종료 코드 1로 끝납니다.
- 변경이 있을 때만 `data.json`을 커밋·푸시합니다. `--no-push`로 생략할 수 있습니다.
- 평일 아침 정기 작업이 이 스크립트를 실행하고, 변화/실패 시에만 보고합니다.

## 실적·배당 갱신 (공식 발표 확인 후)

실적·배당은 자동 수집하지 않습니다. 공식 발표를 확인한 뒤
`data.json`의 `companies.*.earnings`, `dividends`, `sources`를 수정하거나,
검증된 JSON 조각을 병합합니다:

```bash
python3 update_semicon_tracker.py --official-file /path/to/official.json
```

official.json 허용 키: `earnings`(종목별), `dividends`, `dividendNote`,
`earningsNote`, `dram`, `sources`.
