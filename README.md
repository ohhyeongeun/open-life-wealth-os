# Open Life Wealth OS

**MIT-licensed, local-first holistic wealth & life capital dashboard.**  
Track financial assets, ETF real total expense ratios (vs. headline fees), emergency-fund runway, 5/25 band rebalancing, and non-financial life capital (longevity/vitality, social/network capital, knowledge/research, OSS leverage, focus, civic contribution) in a single browser app — **zero backend, zero API keys, zero personal data leaves your device.**

[English](#english) | [한국어](#한국어)

---

## 한국어

### 주요 기능
- **통합 KPI 대시보드**: 금융자산 합계, 비상금 런웨이(Tier A), 퀀트 실부담비용(가중평균 실부담비용 vs 총보수 배수), 비금융 생애자본 지수(0–100)
- **금융 & 퀀트 모듈**: 자산배분 도넛 차트, ETF 총보수 vs 실부담비용 비교, 수입 공백기 비상금 런웨이 계산기(4단계 방어선 판정), 5/25 밴드 리밸런싱 시뮬레이터(무매도 우선 배분)
- **비금융 생애자본 모듈**: 수면·활력(Longevity), 사회·네트워크(Network), 지식·연구(Knowledge), 디지털·OSS 레버리지, 주의력·집중(Focus), 공익·기여(Civic) 6대 영역 레이더 차트 및 슬라이더/마일스톤 체크리스트
- **완전 로컬(Local-First)**: `localStorage` 저장 + **JSON/CSV 가져오기 및 내보내기** 지원 (백엔드 서버·계정 불필요)

### 데이터 프라이버시 & 검증 경계 안내
- 본 공개 저장소에는 **현실의 개인 금융 수치·계좌·이메일·건강 기록이 전혀 포함되어 있지 않으며**, `data/demo.json`의 가상 데모 데이터만 사용합니다.
- **Lean 4 형식 검증 경계**: 연결된 모듈에서 언급되는 Lean 4 검증은 **내부 대수·논리 불변량(가중치 합, 비음수성, 단계 임계치 등)**만 검증하며, 시장 수익률·실증 예측·세무/법률·의학적 타당성을 보증하지 않습니다.
- 본 도구는 교육 및 개인 점검 목적이며 투자·세무·법률·의료 자문이 아닙니다.

### 사용 방법
1. 이 저장소를 포크하거나 다운로드합니다.
2. `index.html`을 브라우저에서 바로 열거나 GitHub Pages로 배포합니다.
3. 상단 **Export JSON / Import JSON**으로 본인만의 데이터를 로컬에서 백업·불러오기 할 수 있습니다.

---

## English

### Features
- **Unified KPI Overview**: Financial capital total, Tier A emergency-fund runway, weighted ETF real total expense ratio vs. headline fee multiplier, and composite Life Capital Index (0–100).
- **Financial & Quant Module**: Asset allocation donut chart, ETF real fee vs. headline fee comparison, interactive emergency-fund runway calculator (Stages 1–4), and 5/25 band buy-only rebalancing simulator.
- **Non-Financial Life Capital Module**: Interactive radar chart & sliders for 6 dimensions (Longevity/Vitality, Social/Network, Knowledge/Research, Digital/OSS Leverage, Focus/Attention, Civic/Contribution) plus customizable milestones.
- **100% Local-First**: Uses browser `localStorage` with built-in **JSON/CSV import & export**. No backend, no tracking, no API keys required.

### Privacy & Formal Verification Notice
- Strictly sanitized: contains **zero real personal financial figures, accounts, emails, contacts, or health records**. Ships with realistic demo data in `data/demo.json`.
- **Lean 4 Verification Boundary**: Any referenced Lean 4 verification proves **internal algebraic/logical invariants only** (e.g., weight sums, non-negativity, stage thresholds). It does **NOT** guarantee market performance, empirical validity, tax/legal eligibility, or medical outcomes.

### License
MIT © 2026 ohhyeongeun
