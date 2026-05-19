
---

## Run `20260516_182558`

- **Date**: 2026-05-16 18:27:51
- **Model**: gemma4:26b
- **Configs tested**: 18

### Summary Table

| Config | think | ctx | temp | top_p | top_k | rep_pen | pred | Q t/s | TC t/s | Quality | Tool✓ | ToolName✓ |
|--------|-------|-----|------|-------|-------|---------|------|-------|--------|---------|-------|----------|
| ctx_2k_no_think | off | 2048 | 0.3 | 0.9 | 40 | 1.1 | 256 | 39.3 | 40.2 | 3/3 | ✓ | ✓ |
| ctx_4k_no_think | off | 4096 | 0.3 | 0.9 | 40 | 1.1 | 256 | 39.2 | 40.4 | 3/3 | ✓ | ✓ |
| ctx_8k_no_think | off | 8192 | 0.3 | 0.9 | 40 | 1.1 | 256 | 39.3 | 40.1 | 3/3 | ✓ | ✓ |
| temp_0.0_greedy | off | 4096 | 0.0 | 1.0 | 1 | 1.0 | 256 | 39.1 | 40.3 | 3/3 | ✓ | ✓ |
| temp_0.1 | off | 4096 | 0.1 | 0.9 | 40 | 1.1 | 256 | 39.3 | 40.5 | 3/3 | ✓ | ✓ |
| temp_0.3 | off | 4096 | 0.3 | 0.9 | 40 | 1.1 | 256 | 39.5 | 40.1 | 3/3 | ✓ | ✓ |
| temp_0.7 | off | 4096 | 0.7 | 0.9 | 40 | 1.1 | 256 | 39.6 | 39.7 | 3/3 | ✓ | ✓ |
| top_p_0.8_k20 | off | 4096 | 0.3 | 0.8 | 20 | 1.1 | 256 | 39.4 | 40.4 | 3/3 | ✓ | ✓ |
| top_p_0.95_k80 | off | 4096 | 0.3 | 0.95 | 80 | 1.1 | 256 | 39.7 | 40.1 | 3/3 | ✓ | ✓ |
| rep_1.0 | off | 4096 | 0.3 | 0.9 | 40 | 1.0 | 256 | 39.4 | 40.0 | 3/3 | ✓ | ✓ |
| rep_1.2 | off | 4096 | 0.3 | 0.9 | 40 | 1.2 | 256 | 39.2 | 40.1 | 3/3 | ✓ | ✓ |
| rep_1.3 | off | 4096 | 0.3 | 0.9 | 40 | 1.3 | 256 | 39.3 | 40.1 | 3/3 | ✓ | ✓ |
| pred_128 | off | 4096 | 0.3 | 0.9 | 40 | 1.1 | 128 | 39.6 | 40.2 | 3/3 | ✓ | ✓ |
| pred_512 | off | 4096 | 0.3 | 0.9 | 40 | 1.1 | 512 | 39.7 | 40.2 | 3/3 | ✓ | ✓ |
| think_on_temp0.1 | on | 4096 | 0.1 | 0.9 | 40 | 1.1 | 512 | 37.3 | 38.4 | 0/3 | ✓ | ✓ |
| think_off_temp0.1 | off | 4096 | 0.1 | 0.9 | 40 | 1.1 | 256 | 39.5 | 40.4 | 3/3 | ✓ | ✓ |
| tool_greedy_no_think | off | 4096 | 0.0 | 1.0 | 1 | 1.0 | 128 | 39.8 | 39.7 | 3/3 | ✓ | ✓ |
| tool_low_temp_no_think | off | 4096 | 0.1 | 0.9 | 20 | 1.05 | 128 | 39.8 | 40.4 | 3/3 | ✓ | ✓ |

### Response Detail

<details><summary><b>ctx_2k_no_think</b></summary>

**quality** | think=False | 39.33 t/s | TTFT 7497ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.21 t/s | TTFT 545ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>ctx_4k_no_think</b></summary>

**quality** | think=False | 39.25 t/s | TTFT 7787ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.38 t/s | TTFT 529ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>ctx_8k_no_think</b></summary>

**quality** | think=False | 39.28 t/s | TTFT 7541ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.14 t/s | TTFT 531ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>temp_0.0_greedy</b></summary>

**quality** | think=False | 39.07 t/s | TTFT 7708ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.27 t/s | TTFT 529ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>temp_0.1</b></summary>

**quality** | think=False | 39.28 t/s | TTFT 408ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.45 t/s | TTFT 521ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>temp_0.3</b></summary>

**quality** | think=False | 39.46 t/s | TTFT 420ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.15 t/s | TTFT 513ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>temp_0.7</b></summary>

**quality** | think=False | 39.65 t/s | TTFT 410ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 39.74 t/s | TTFT 514ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>top_p_0.8_k20</b></summary>

**quality** | think=False | 39.37 t/s | TTFT 414ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.38 t/s | TTFT 514ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>top_p_0.95_k80</b></summary>

**quality** | think=False | 39.69 t/s | TTFT 416ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.09 t/s | TTFT 518ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>rep_1.0</b></summary>

**quality** | think=False | 39.43 t/s | TTFT 416ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.01 t/s | TTFT 515ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>rep_1.2</b></summary>

**quality** | think=False | 39.21 t/s | TTFT 420ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.11 t/s | TTFT 514ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>rep_1.3</b></summary>

**quality** | think=False | 39.29 t/s | TTFT 416ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.1 t/s | TTFT 526ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>pred_128</b></summary>

**quality** | think=False | 39.62 t/s | TTFT 415ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.17 t/s | TTFT 530ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>pred_512</b></summary>

**quality** | think=False | 39.7 t/s | TTFT 432ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.2 t/s | TTFT 540ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>think_on_temp0.1</b></summary>

**quality** | think=True | 37.29 t/s | TTFT 14383ms | 512 tokens

```

```

**tool_call** | think=True | 38.39 t/s | TTFT 2998ms | 118 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>think_off_temp0.1</b></summary>

**quality** | think=False | 39.51 t/s | TTFT 431ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.36 t/s | TTFT 535ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>tool_greedy_no_think</b></summary>

**quality** | think=False | 39.8 t/s | TTFT 418ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 39.67 t/s | TTFT 526ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

<details><summary><b>tool_low_temp_no_think</b></summary>

**quality** | think=False | 39.8 t/s | TTFT 424ms | 73 tokens

```
1. The First Law of Thermodynamics states that energy cannot be created or destroyed, only transformed from one form to another.
2. The Second Law of Thermodynamics states that the total entropy of an isolated system can never decrease over time.
3. The Third Law of Thermodynamics states that the entropy of a perfect crystal approaches zero as the temperature approaches absolute zero.
```

**tool_call** | think=False | 40.44 t/s | TTFT 537ms | 24 tokens

```
{"tool": "search_web", "parameters": {"query": "latest news about Apple M4 chip"}}
```

</details>

