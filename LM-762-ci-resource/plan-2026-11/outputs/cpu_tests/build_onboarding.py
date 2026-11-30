"""Inject the lean, zero-duplication Newbie Onboarding Guide (#gates/guide: 0a–0b) into 06_PR_TO_CI_VISUAL.html.

Covers the Master Specification without duplicating existing tables (#gJobs, #fm, #ffg, #obsTrendBody):
  0a · LMCache Mental Model & 28-Area Architecture Jump Map (Prompt Lifecycle + 4-Tier Storage + 5 Core Concepts + 7-Layer Quick Jump to #fm)
  0b · 5-Min CI Quickstart, Local CPU Runbook & Zero-Cost Data Pipeline (Merge vs Release Gates + Copyable CLI + Local Troubleshooting + 90-Day Sync)
"""
import re

from pathlib import Path as _Path  # noqa: E402
# the page sits in Plan/2026-11/, two levels above outputs/cpu_tests/
PAGE = str(_Path(__file__).resolve().parents[2] / "06_PR_TO_CI_VISUAL.html")

HTML = r"""
<!-- ONBOARD:HTML:START -->
<!-- content plan 4.9 (2026-11-29): the LMCache explainer, "run tests on a laptop", the error table and "how the page data is
     refreshed" belong in the repo docs and are no longer emitted; the gate table lives in Gates & tests (#mergeGate, build_gates.py).
     The old sections stay below inside a <template> so nothing is lost and no script sees them. -->
<template id="obRetired">
<section class="card" data-tab="guide">
  <div class="head"><h2>0a · How LMCache works and where the 28 areas live</h2>
  <p class="sub">The prompt lifecycle, the storage tiers, five codebase terms and a jump table to the 28 feature areas.</p></div>
  <div id="obMental"></div>
</section>
<section class="card" data-tab="guide">
  <div class="head"><h2>0b · Gates, local test runs and data refresh</h2>
  <p class="sub">What blocks a merge and a release, pytest commands for a laptop (no GPU) and how the page data is refreshed.</p></div>
  <div id="obRunbook"></div>
</section>
</template>
<!-- ONBOARD:HTML:END -->
"""

CSS = r"""
/* ONBOARD:CSS:START */
/* round 4 (Slate Ledger): plain tables on the page surface, sentence-case sub-headings, no coloured edges, no emoji */
.ob-lead{margin:0 0 var(--sp-4);font-size:var(--fs-body);line-height:var(--lh-body);color:var(--text-2);max-width:880px}
.ob-subh{margin:var(--sp-5) 0 var(--sp-2);font:var(--fw-semibold) var(--fs-body)/var(--lh-body) var(--font);color:var(--text-1)}
.ob-subh:first-child{margin-top:0}
.ob-t{margin-bottom:var(--sp-2)}
.ob-t td.k{width:220px;font-weight:var(--fw-semibold);color:var(--text-1)}
.ob-t td.k .n{display:inline-block;min-width:20px;color:var(--text-3);font-weight:var(--fw-regular);font-variant-numeric:tabular-nums}
.ob-t td.lat{width:1%;white-space:nowrap;color:var(--text-3)}
.ob-t td.d{color:var(--text-2)}
.ob-t code{font:var(--fs-code)/var(--lh-code) var(--mono);overflow-wrap:anywhere}
.ob-achips{display:flex;flex-wrap:wrap;gap:6px}
.ob-achip{all:unset;cursor:pointer;display:inline-flex;align-items:center;gap:6px;height:24px;padding:0 8px;border-radius:var(--r-ctl);border:1px solid var(--border);background:var(--surface-1);font-size:var(--fs-label);color:var(--text-1);max-width:100%;box-sizing:border-box}
.ob-achip:hover{border-color:var(--accent-border);background:var(--surface-2)}
.ob-achip:focus-visible{outline:2px solid var(--focus)}
.ob-achip .no{color:var(--text-3);font-variant-numeric:tabular-nums}
.ob-achip b{font-weight:var(--fw-medium);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ob-achip small{color:var(--text-3);font-size:var(--fs-label);font-variant-numeric:tabular-nums}
.ob-cmd-list{display:flex;flex-direction:column;border:1px solid var(--border);border-radius:var(--r-box);margin-bottom:var(--sp-4);overflow:hidden}
.ob-cmd{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px 12px;align-items:center;padding:var(--sp-3) var(--sp-4);border-top:1px solid var(--divider)}
.ob-cmd:first-child{border-top:0}
.ob-cmd .hd{font-size:var(--fs-body-sm);color:var(--text-1);font-weight:var(--fw-medium)}
.ob-cmd pre{grid-column:1/-1;margin:0;padding:8px 10px;border-radius:var(--r-ctl);background:var(--surface-2);font:var(--fs-code)/var(--lh-code) var(--mono);overflow-x:auto;color:var(--text-1);white-space:pre}
@media (max-width:767px){.ob-t td.k{width:auto}.rd-table.rd-list.ob-t tr{grid-template-columns:minmax(0,1fr)}.ob-t td.lat{white-space:normal}.ob-cmd{padding:var(--sp-3)}}
/* ONBOARD:CSS:END */
"""

JS = r"""
<!-- ONBOARD:JS:START -->
<script>
(function(){
  const CD=JSON.parse(document.getElementById('cpuData').textContent);
  const $=s=>document.querySelector(s);
  const el=(t,a={},...kids)=>{const e=document.createElement(t);for(const[k,v]of Object.entries(a)){if(v==null)continue;if(k==='class')e.className=v;else if(k==='style')e.style.cssText=v;else if(k.startsWith('on'))e.addEventListener(k.slice(2),v);else e.setAttribute(k,v);}
    kids.flat().forEach(c=>{if(c==null||c===false)return;e.append(c.nodeType?c:document.createTextNode(String(c)));});return e;};
  const V=()=>(window.I18N&&I18N.lang==='vi')?1:0, T=(en,vi)=>V()?vi:en;
  const fmt=n=>Number(n).toLocaleString('en-US');
  const trStr=s=>(window.I18N?I18N.t(s):s);

  const AC={},GN={};{let gi=0,ii=0,last=null;CD.areas.forEach(a=>{if(a.group!==last){last=a.group;gi++;ii=0;GN[a.group]=gi;}AC[a.id]=gi+'.'+(++ii);});}

  function jumpArea(aid){
    if(window.vizNav)vizNav.show('cpu','tiers',false);
    setTimeout(()=>{
      const row=document.querySelector(`#fm tr.ar[data-area="${aid}"]`);
      if(!row)return;
      if(row.getAttribute('aria-expanded')!=='true')row.click();
      row.scrollIntoView({behavior:'smooth',block:'center'});
    },60);
  }

  function rMental(){
    const w=$('#obMental');if(!w)return;w.replaceChildren();
    w.append(el('p',{class:'ob-lead'},
      T('LMCache is a KV cache layer for LLM engines (vLLM, SGLang, TensorRT-LLM). ',
        'LMCache là lớp KV cache cho các LLM engine (vLLM, SGLang, TensorRT-LLM). '),
      T('It stores the KV cache of long prompts in CPU RAM (L1) or disk / cloud (L2) and loads it back to the GPU, so a repeated prompt does not have to be computed again and the first token comes sooner.',
        'Nó lưu KV cache của prompt dài vào RAM CPU (L1) hoặc ổ đĩa / cloud (L2) rồi nạp lại vào GPU, nên prompt lặp lại không phải tính lại và token đầu tiên ra sớm hơn.')
    ));

    w.append(el('div',{class:'ob-subh'},T('Prompt lifecycle','Vòng đời của một prompt')));
    const flow=el('tbody');
    [
      [T('Step 1 · Lookup','Bước 1 · Tra cứu'),T('1 · Lookup (Chunk & Hash)','1 · Lookup (Cắt chunk & Băm)'),
       T('Splits the prompt into fixed 256-token Chunks → computes rolling hash (SHA256 / Blake3) into a unique Cache Key → queries the storage index.',
         'Cắt prompt thành các Chunk (256 tokens) → băm cuộn (SHA256 / Blake3) thành Cache Key duy nhất → hỏi danh bạ xem kho đã có chưa.')],
      [T('Step 2 · Hit / Miss','Bước 2 · Trúng / Trượt'),T('2 · Hit / Miss (Retrieve)','2 · Hit / Miss (Nạp thẳng VRAM)'),
       T('Hit → Retrieve copies the KV tensors into GPU memory through zero-copy shared memory, so the GPU skips prefill. Miss → the GPU computes prefill as usual.',
         'Hit → Retrieve chép KV tensor vào bộ nhớ GPU qua shared memory zero-copy, nên GPU bỏ qua bước prefill. Miss → GPU tính prefill như bình thường.')],
      [T('Step 3 · Store','Bước 3 · Lưu đệm'),T('3 · Store (Offload KV)','3 · Store (Xả đệm KV)'),
       T('After prefill/decode finishes, the GPU worker calls Store to offload newly generated KV tensors into LMCache for future requests.',
         'Sau khi tính xong, GPU worker gọi lệnh Store xả KV tensor mới sinh vào LMCache để các request sau tái sử dụng.')],
      [T('Step 4 · Prefetch','Bước 4 · Nạp trước'),T('4 · Prefetch (Pre-warm)','4 · Prefetch (Kéo trước vào RAM)'),
       T('Asynchronously pulls candidate KV chunks from L2 disk/network into fast L1 Host DRAM before GPU inference begins.',
         'Kéo trước các chunk KV tiềm năng từ ổ cứng/mạng (L2) lên RAM máy chủ (L1) trước khi GPU bắt đầu suy luận.')],
      [T('Step 5 · Eviction','Bước 5 · Dọn dẹp'),T('5 · Eviction (LRU / ARC)','5 · Eviction (Thu hồi bộ nhớ)'),
       T('Automatically evicts cold/old KV chunks using LRU or ARC policies when L1/L2 memory reaches its capacity quota.',
         'Tự động dọn dẹp các chunk cũ, ít dùng theo thuật toán LRU / ARC khi bộ nhớ chạm ngưỡng giới hạn (Quota).')]
    ].forEach(([sn,t,d])=>flow.append(el('tr',{class:'ob-step'},el('td',{class:'k'},t.replace(/^\d+ · /,'')),el('td',{class:'d'},d))));
    w.append(el('table',{class:'rd-table rd-list ob-t'},el('thead',{},el('tr',{},el('th',{},T('Step','Bước')),el('th',{},T('What happens','Điều gì xảy ra')))),flow));

    w.append(el('div',{class:'ob-subh'},T('Storage and transfer tiers','Tầng lưu trữ và truyền tải')));
    const g4=el('tbody');
    [
      [T('L1 (host DRAM)','L1 (RAM máy chủ)'),T('µs latency · Hot tier','Độ trễ µs · Tầng nóng'),'#10b981',
       T('In-memory cache in CPU RAM, CXL or Device-DAX. It uses pinned memory, ref-count locks and LRU / ARC eviction.',
         'Cache trong bộ nhớ: RAM CPU, CXL hoặc Device-DAX. Dùng bộ nhớ ghim (pinned), khoá ref-count và thu hồi LRU / ARC.')],
      [T('L2 (persistent)','L2 (lưu trữ bền vững)'),T('ms latency · Multi-node','Độ trễ ms · Đa cụm node'),'#3b82f6',
       T('Durable storage tier across Local NVMe SSD (O_DIRECT), AWS S3, MinIO, Valkey/Redis, Bigtable, Mooncake, NIXL, and HF3FS.',
         'Tầng lưu trữ bền vững trên NVMe SSD cục bộ (O_DIRECT), S3, MinIO, Valkey/Redis, Bigtable, Mooncake, NIXL và HF3FS để chia sẻ đa node.')],
      [T('P2P transfer','Truyền ngang hàng P2P'),T('Direct GPU ↔ GPU','Truyền trực tiếp GPU ↔ GPU'),'#8b5cf6',
       T('GPU worker nodes send KV cache to each other directly over the network, so the shared storage server is not in the path.',
         'Các GPU node gửi KV cache trực tiếp cho nhau qua mạng, không cần đi qua máy chủ lưu trữ chung.')],
      [T('GDS (direct DMA)','GDS (đọc/ghi DMA)'),T('NVMe ↔ GPU VRAM','Đọc/ghi thẳng NVMe ↔ VRAM'),'#f59e0b',
       T('GPU Direct Storage (cuFile / hipFile / muFile / uGDS) streams KV between NVMe disks and GPU VRAM via DMA, bypassing CPU RAM.',
         'GPU Direct Storage (cuFile / hipFile / muFile / uGDS) đọc/ghi thẳng từ ổ NVMe vào VRAM GPU qua đường DMA, bỏ qua nghẽn CPU RAM.')]
    ].forEach(([name,lat,col,desc])=>g4.append(el('tr',{},el('td',{class:'k'},name),el('td',{class:'lat'},lat),el('td',{class:'d wide'},desc))));
    w.append(el('table',{class:'rd-table rd-list ob-t'},el('thead',{},el('tr',{},el('th',{},T('Tier','Tầng')),el('th',{},T('Latency','Độ trễ')),el('th',{},T('What it is','Là gì')))),g4));

    w.append(el('div',{class:'ob-subh'},T('Codebase terms','Thuật ngữ trong codebase')));
    const pil=el('tbody');
    [
      [T('CacheBlend (non-prefix reuse)','CacheBlend (tái sử dụng phi tiền tố)'),
       T('Reuses KV of RAG documents placed in the middle of prompts (not just prefix) by selectively recalculating RoPE positional rotations.',
         'Tái sử dụng KV của đoạn tài liệu nằm ở bất kỳ đâu giữa prompt (không chỉ ở đầu câu) bằng cách tính toán lại góc quay vị trí RoPE.')],
      [T('Lazy offload and token dropping','Lazy offload và bỏ token dư'),
       T('Defers KV store operations until GPU blocks are about to be evicted by vLLM; drops non-critical tokens to save memory.',
         'Hoãn ghi KV cho tới khi block trên GPU sắp bị vLLM thu hồi (evict); kết hợp loại bỏ các token dư thừa để tiết kiệm bộ nhớ.')],
      [T('DeepSeek MLA and hybrid KV layouts','Định dạng tensor DeepSeek MLA và Mamba'),
       T('Dedicated KV layout adapters for Multi-head Latent Attention (DeepSeek V2/V3), Mamba state space, and sliding-window models.',
         'Bộ chuyển đổi cấu trúc tensor chuyên biệt cho chuẩn nén KV Multi-head Latent Attention (DeepSeek V2/V3) và kiến trúc lai Mamba.')],
      [T('Serde (quantization and encryption)','Serde (lượng tử hoá và mã hoá)'),
       T('Compresses KV tensors via FP8, asymmetric K16/V8, or TurboQuant and encrypts with AES-GCM before writing to L2 storage.',
         'Lượng tử hoá nén KV (FP8, K16/V8, TurboQuant) và mã hoá bảo mật AES-GCM trước khi ghi xuống tầng lưu trữ L2.')],
      [T('Dual KV datapath','Hai đường truyền KV (LMCache và engine)'),
       T('LMCache-driven (default on CUDA/NPU: server reads GPU VRAM directly via IPC/SHM zero-copy) vs Engine-driven (worker copies via shm/inline).',
         'LMCache-driven (mặc định trên CUDA/NPU: server đọc thẳng VRAM qua IPC/SHM zero-copy) và Engine-driven (worker gom/chép qua shm hoặc inline).')]
    ].forEach(([k,v])=>pil.append(el('tr',{},el('td',{class:'k'},k),el('td',{class:'d'},v))));
    w.append(el('table',{class:'rd-table rd-list ob-t'},el('thead',{},el('tr',{},el('th',{},T('Term','Thuật ngữ')),el('th',{},T('Meaning','Ý nghĩa')))),pil));

    w.append(el('div',{class:'ob-subh'},T('Feature areas by layer (click an area to open it in CPU coverage)','Feature area theo tầng (bấm một area để mở trong độ phủ CPU)')));
    const tbl=el('table',{class:'rd-table rd-list ob-t'}),tb=el('tbody');
    tbl.append(el('thead',{},el('tr',{},
      el('th',{},T('Layer','Tầng')),
      el('th',{},T('Feature areas · passed unit tests','Feature area · unit test pass'))
    )),tb);
    const groups=[...new Set(CD.areas.map(a=>a.group))];
    groups.forEach(g=>{
      const chips=el('div',{class:'ob-achips'});
      CD.areas.filter(a=>a.group===g).forEach(a=>{
        const role=(CD.gloss.roles[a.id]||CD.gloss.roles.other)[V()];
        chips.append(el('button',{class:'ob-achip',type:'button',title:`${role}\nCode: ${a.code}`,onclick:()=>jumpArea(a.id)},
          el('span',{class:'no'},AC[a.id]),
          el('b',{},trStr(a.name)),
          el('small',{},`${fmt(a.passed)}`)
        ));
      });
      tb.append(el('tr',{},el('td',{class:'k'},el('span',{class:'n'},String(GN[g])),trStr(g)),el('td',{class:'wide'},chips)));
    });
    w.append(tbl);
  }

  function rRunbook(){
    const w=$('#obRunbook');if(!w)return;w.replaceChildren();
    // TL;DR only: the per-job list is the table "1 · Merge & release gates" right below; findings live in #cpu/findings
    w.append(el('div',{class:'ob-subh'},T('Merge gate and release gate','Gate merge và gate release')));
    const gates=el('tbody');
    gates.append(
      el('tr',{},
        el('td',{class:'k'},T('Merge gate','Gate merge')),el('td',{class:'lat'},el('span',{class:'rd-chip fail'},T('Blocks merge','Chặn merge'))),
        el('td',{class:'d wide'},T('Draft PR: DCO, Check code quality and GHA Test on py3.12 only; no Buildkite GPU job runs. Ready PR: DCO, Check code quality, k3-unit-tests and k3-multiprocess-test must pass (the heavy MP suite is bypassed unless labelled), and MP smoke runs as advisory.',
                      'PR nháp: DCO, Check code quality và GHA Test chỉ trên py3.12; không chạy job GPU Buildkite nào. PR ready: phải đạt DCO, Check code quality, k3-unit-tests và k3-multiprocess-test (bộ MP nặng được bỏ qua nếu không gắn nhãn), còn MP smoke chạy để tham khảo.'))
      ),
      el('tr',{},
        el('td',{class:'k'},T('Release gate','Gate release')),el('td',{class:'lat'},el('span',{class:'rd-chip attn'},T('Blocks release','Chặn release'))),
        el('td',{class:'d wide'},T('publish.yml builds the PyPI wheels and Docker images only if GHA Test passes on py3.11–3.14. On PRs that job is advisory, so a red GHA Test does not block the merge but does block the next release.',
                      'publish.yml chỉ build PyPI wheel và Docker image khi GHA Test đạt trên py3.11–3.14. Ở PR job này chỉ tham khảo, nên GHA Test đỏ không chặn merge nhưng sẽ chặn bản phát hành tiếp theo.'))
      )
    );
    w.append(el('table',{class:'rd-table rd-list ob-t'},el('thead',{},el('tr',{},el('th',{},T('Gate','Gate')),el('th',{},T('Blocks','Chặn')),el('th',{},T('What runs','Chạy gì')))),gates));
    w.append(el('p',{class:'ob-lead'},
      el('a',{href:'#cpu/cost',onclick:e=>{e.preventDefault();window.vizNav&&vizNav.show('cpu','findings');}},T('Known gaps in these gates → Findings','Lỗ hổng đã biết của các gate → Phát hiện'))));

    w.append(el('div',{class:'ob-subh'},T('Run tests on a laptop (no GPU)','Chạy test trên laptop (không cần GPU)')));
    const cmdGrid=el('div',{class:'ob-cmd-list'});
    [
      [T('1. Run all fast CPU tests (skip CUDA & accelerators)','1. Chạy toàn bộ test CPU nhanh (bỏ qua CUDA & thiết bị tăng tốc)'),
       'pytest -m "not (cuda or musa or xpu or npu or neuron or rbln)" tests/'],
      [T('2. Run a single feature area (e.g. CacheBlend or Lazy Offload)','2. Chạy riêng một phân khu (ví dụ CacheBlend hoặc Lazy Offload)'),
       'pytest tests/v1/multiprocess/test_blend.py\npytest tests/v1/test_lazy_offload.py'],
      [T('3. Fail-fast on first error & print 10 slowest tests','3. Dừng ngay ở lỗi đầu tiên & hiện 10 test chậm nhất'),
       'pytest -m "not (cuda or musa or xpu or npu or neuron or rbln)" --maxfail=1 --durations=10 tests/'],
      [T('4. Incremental sync & verify this All-in-One HTML (< 15s)','4. Đồng bộ vi sai & kiểm định trang HTML All-in-One (< 15s)'),
       'python -I -X utf8 sync_incremental.py\npython -I -X utf8 verify_page.py']
    ].forEach(([title,code])=>{
      const btn=el('button',{class:'rd-btn sm cp',type:'button',onclick:()=>{
        navigator.clipboard&&navigator.clipboard.writeText(code);
        btn.textContent=T('Copied','Đã chép');
        setTimeout(()=>{btn.textContent=T('Copy command','Chép lệnh');},1500);
      }},T('Copy command','Chép lệnh'));
      cmdGrid.append(el('div',{class:'ob-cmd'},el('div',{class:'hd'},title.replace(/^\d+\. /,'')),btn,el('pre',{},el('code',{},code))));
    });
    w.append(cmdGrid);

    const tbl=el('table',{class:'rd-table rd-list ob-t'}),tb=el('tbody');
    tbl.append(el('thead',{},el('tr',{},
      el('th',{},T('Error','Lỗi')),
      el('th',{},T('Cause','Nguyên nhân')),
      el('th',{},T('Fix','Cách sửa'))
    )),tb);
    [
      ['ZMQError: Address already in use / Socket hang',
       T('Stale pytest or lmcache server subprocess still holding ZMQ / gRPC ports from a previous run.',
         'Tiến trình pytest hoặc lmcache server cũ bị treo vẫn đang chiếm giữ port ZMQ / gRPC.'),
       T('Kill lingering python/pytest processes holding the port; use ephemeral free ports in fixtures.',
         'Tắt các tiến trình pytest/lmcache cũ còn treo; dùng port động tự do trong fixture.')],
      ['ModuleNotFoundError: No module named \'vllm\'',
       T('327 vLLM MP connector & lazy offload tests import vLLM classes (skipped silently on k3 GPU pod).',
         '327 test cầu nối vLLM MP & lazy offload import class từ vLLM (bị skip âm thầm trên k3 GPU pod).'),
       T('Install the vLLM wheel + NO_GPU_EXT=1 pip install -e . (matches GHA test.yml setup).',
         'Cài đặt vLLM wheel kết hợp NO_GPU_EXT=1 pip install -e . theo đúng cấu hình GHA test.yml.')],
      ['HTTP 401 / Timeout in test_create_workload.py',
       T('Unit test makes 13 real HTTP requests to huggingface.co to download a tokenizer.',
         'Unit test gọi mạng thật 13 lần tới huggingface.co để tải tokenizer.'),
       T('Pass -k "not test_create_workload" when running offline, or mock AutoTokenizer in the test.',
         'Thêm cờ -k "not test_create_workload" khi chạy offline, hoặc mock AutoTokenizer trong test.')]
    ].forEach(([sym,cause,fix])=>tb.append(el('tr',{},el('td',{class:'wide'},el('code',{},sym)),el('td',{class:'d wide'},cause),el('td',{class:'d wide'},fix))));
    w.append(tbl);

    w.append(el('div',{class:'ob-subh'},T('How the page data is refreshed','Cách dữ liệu trang được làm mới')));
    const pipe=el('tbody');
    [
      [T('1. Local run only (observe_collect.py)','1. Chỉ chạy local (observe_collect.py)'),
       T('Page data is updated only by local runs: run observe_collect.py, then build_page.py. No refresh from the browser, no CI/CD.',
         'Dữ liệu trang chỉ cập nhật bằng lần chạy local: chạy observe_collect.py rồi build_page.py. Không làm mới từ trình duyệt, không CI/CD.')],
      [T('2. Incremental sync from a checkpoint (sync_incremental.py)','2. Đồng bộ phần mới từ mốc thời gian (sync_incremental.py)'),
       T('Reads the "made" timestamp watermark in report_data.json and queries only the last 48h delta from GitHub API. Finishes in ~10 seconds instead of scanning full history.',
         'Đọc mốc thời gian "made" trong report_data.json và chỉ kéo dữ liệu thay đổi trong 48 giờ gần nhất từ GitHub API. Chạy xong trong ~10 giây thay vì quét lại từ đầu.')],
      [T('3. Keep only the last 90 days','3. Chỉ giữ 90 ngày gần nhất'),
       T('Drops PR and run records older than 90 days before it rebuilds 06_PR_TO_CI_VISUAL.html, so the page does not grow with time.',
         'Bỏ các bản ghi PR và run cũ hơn 90 ngày trước khi build lại 06_PR_TO_CI_VISUAL.html, nên trang không phình ra theo thời gian.')]
    ].forEach(([h,p])=>pipe.append(el('tr',{},el('td',{class:'k'},h.replace(/^\d+\. /,'')),el('td',{class:'d'},p))));
    w.append(el('table',{class:'rd-table rd-list ob-t'},el('thead',{},el('tr',{},el('th',{},T('Step','Bước')),el('th',{},T('What it does','Làm gì')))),pipe));
  }

  function renderAll(){rMental();rRunbook();}
  addEventListener('langchange',renderAll);
  renderAll();
})();
</script>
<!-- ONBOARD:JS:END -->
"""


def put(page, start, end, block, anchor):
    if start in page:
        return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: block.strip(), page, flags=re.S)
    i = page.index(anchor)
    return page[:i] + block.strip() + "\n" + page[i:]


def main():
    page = open(PAGE, encoding="utf-8").read()
    page = put(page, "/* ONBOARD:CSS:START */", "/* ONBOARD:CSS:END */", CSS, "@media (max-width:980px)")
    page = put(page, "<!-- ONBOARD:HTML:START -->", "<!-- ONBOARD:HTML:END -->", HTML, "<!-- GATES:HTML:START -->")
    page = put(page, "<!-- ONBOARD:JS:START -->", "<!-- ONBOARD:JS:END -->", JS, "</body>")
    open(PAGE, "w", encoding="utf-8").write(page)
    print("onboard: injected #gates/guide (0a..0b)")


if __name__ == "__main__":
    main()
