const WORKFLOW_STEPS = ["识别并生成", "爬取配图", "人工审核", "自动填报"];
const EXCEL_WORKFLOW_STEPS = ["解析表格", "补全百科", "爬取配图", "人工审核", "自动填报", "写入记录"];
const EXCEL_AUTO_WORKFLOW_STEPS = ["解析表格", "补全百科", "爬取配图", "自动填报", "写入记录"];

const EDITABLE_FIELDS = [
  { key: "plant_chinese_name", label: "植物中文名", type: "text" },
  { key: "plant_latin_name", label: "拉丁名", type: "text" },
  { key: "plant_family", label: "科别归类", type: "text" },
  { key: "light_requirement", label: "光度要求", type: "select", options: ["强向阳直射", "明亮散射光", "喜阴耐暗"] },
  { key: "pet_toxicity", label: "宠物毒性", type: "select", options: ["宠物友好型", "家有萌宠禁区"] },
  {
    key: "cultivation_difficulty",
    label: "栽培难度",
    type: "select",
    options: ["新手推荐", "中级挑战", "骨灰磨炼"],
  },
  { key: "water_requirement", label: "水分需求", type: "textarea", rows: 2 },
  { key: "plant_description", label: "植物履历与养护偏好", type: "textarea", rows: 5 },
  { key: "care_secrets", label: "养护秘笈", type: "textarea", rows: 4 },
];

const elements = {
  form: document.getElementById("upload-form"),
  input: document.getElementById("user_input"),
  excelFile: document.getElementById("excel_file"),
  skipApproval: document.getElementById("skip_approval"),
  textInputGroup: document.getElementById("text-input-group"),
  excelInputGroup: document.getElementById("excel-input-group"),
  modeTabs: document.querySelectorAll(".mode-tab"),
  submitBtn: document.getElementById("submit-btn"),
  submitHint: document.getElementById("submit-hint"),
  loading: document.getElementById("loading"),
  loadingText: document.getElementById("loading-text"),
  resultPanel: document.getElementById("result-panel"),
  statusBar: document.getElementById("status-bar"),
  statusTitle: document.getElementById("status-title"),
  statusMeta: document.getElementById("status-meta"),
  errorBox: document.getElementById("error-box"),
  approvalActions: document.getElementById("approval-actions"),
  approveBtn: document.getElementById("approve-btn"),
  rejectBtn: document.getElementById("reject-btn"),
  resultGrid: document.getElementById("result-grid"),
  imageCard: document.getElementById("image-card"),
  infoCard: document.getElementById("info-card"),
  stepItems: document.querySelectorAll(".step"),
  chips: document.querySelectorAll(".chip"),
};

let currentThreadId = null;
let currentInputMode = "text";
let stepTimer = null;

function getActiveSteps() {
  if (currentInputMode === "excel") {
    return elements.skipApproval?.checked ? EXCEL_AUTO_WORKFLOW_STEPS : EXCEL_WORKFLOW_STEPS;
  }
  return WORKFLOW_STEPS;
}

function isExcelAutoMode() {
  return currentInputMode === "excel" && Boolean(elements.skipApproval?.checked);
}

function toPictureUrl(path) {
  if (!path) return "";
  const filename = path.split(/[/\\]/).pop();
  return `/picture/${encodeURIComponent(filename)}`;
}

function setSteps(activeIndex) {
  elements.stepItems.forEach((item, index) => {
    item.classList.remove("active", "done");
    if (activeIndex < 0) return;
    if (index < activeIndex) item.classList.add("done");
    if (index === activeIndex) item.classList.add("active");
  });
}

function animateStepsWhileLoading(maxStep) {
  const steps = getActiveSteps();
  let index = 0;
  setSteps(0);
  return setInterval(() => {
    index = Math.min(index + 1, maxStep);
    setSteps(index);
    elements.loadingText.textContent = `正在执行：${steps[index]}...`;
    if (index >= maxStep) {
      clearInterval(stepTimer);
      stepTimer = null;
    }
  }, 2200);
}

function renderTags(data) {
  return [
    data.plant_family,
    data.light_requirement,
    data.pet_toxicity,
    data.cultivation_difficulty,
    data.water_requirement,
  ]
    .filter(Boolean)
    .map((text) => `<span class="tag">${escapeHtml(text)}</span>`)
    .join("");
}

function renderInfo(data) {
  const batchMeta =
    data.input_mode === "excel" && data.total_plant_count > 1
      ? `<div class="batch-meta">批量进度：第 ${data.current_plant_number || 1} / ${data.total_plant_count} 条 · 已完成 ${data.batch_completed_count || 0} 条</div>`
      : "";

  return `
    ${batchMeta}
    <div class="plant-title">${escapeHtml(data.plant_chinese_name || "—")}</div>
    <div class="plant-latin">${escapeHtml(data.plant_latin_name || "—")}</div>
    <div class="tags">${renderTags(data)}</div>
    <div class="field-block">
      <h3>植物履历与养护偏好</h3>
      <p>${escapeHtml(data.plant_description || "—")}</p>
    </div>
    <div class="field-block">
      <h3>养护秘笈</h3>
      <p>${escapeHtml(data.care_secrets || "—")}</p>
    </div>
  `;
}

function renderEditableInfo(data) {
  const batchMeta =
    data.input_mode === "excel" && data.total_plant_count > 1
      ? `<div class="batch-meta">批量进度：第 ${data.current_plant_number || 1} / ${data.total_plant_count} 条 · 已完成 ${data.batch_completed_count || 0} 条</div>`
      : "";

  function renderField(field) {
    const value = data[field.key] || "";
    const inputId = `edit-${field.key}`;

    if (field.type === "select") {
      const optionsList = [...field.options];
      if (value && !optionsList.includes(value)) {
        optionsList.unshift(value);
      }
      const options = optionsList
        .map((option) => {
          const selected = option === value ? " selected" : "";
          return `<option value="${escapeHtml(option)}"${selected}>${escapeHtml(option)}</option>`;
        })
        .join("");
      return `
        <div class="review-field">
          <label for="${inputId}">${escapeHtml(field.label)}</label>
          <select id="${inputId}" name="${field.key}">${options}</select>
        </div>
      `;
    }

    if (field.type === "textarea") {
      return `
        <div class="review-field">
          <label for="${inputId}">${escapeHtml(field.label)}</label>
          <textarea id="${inputId}" name="${field.key}" rows="${field.rows || 3}">${escapeHtml(value)}</textarea>
        </div>
      `;
    }

    return `
      <div class="review-field">
        <label for="${inputId}">${escapeHtml(field.label)}</label>
        <input id="${inputId}" name="${field.key}" type="text" value="${escapeHtml(value)}" />
      </div>
    `;
  }

  const textFields = EDITABLE_FIELDS.filter((field) => field.type === "text");
  const otherFields = EDITABLE_FIELDS.filter((field) => field.type !== "text");

  return `
    ${batchMeta}
    <form class="review-form" id="review-form">
      <div class="review-field-row">
        ${textFields.map(renderField).join("")}
      </div>
      ${otherFields.map(renderField).join("")}
    </form>
  `;
}

function collectPlantEdits() {
  const edits = {};
  EDITABLE_FIELDS.forEach((field) => {
    const input = document.getElementById(`edit-${field.key}`);
    if (!input) return;
    edits[field.key] = input.value.trim();
  });
  return edits;
}

function renderImage(data) {
  const localPath = (data.plant_image_path_list || [])[0];
  const imageUrl = localPath ? toPictureUrl(localPath) : data.plant_image_url;

  if (!imageUrl) {
    return `
      <div class="image-placeholder">暂无配图</div>
      <div class="image-caption">图片爬取失败或未返回路径</div>
    `;
  }

  return `
    <img src="${escapeHtml(imageUrl)}" alt="${escapeHtml(data.plant_chinese_name || "plant")}" />
    <div class="image-caption">${escapeHtml(imageUrl)}</div>
  `;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function batchStatusText(data) {
  if (data.input_mode !== "excel" || !data.total_plant_count) {
    return "";
  }
  return ` · 第 ${data.current_plant_number || 1}/${data.total_plant_count} 条`;
}

function setApprovalVisible(visible) {
  elements.approvalActions.hidden = !visible;
  elements.approveBtn.disabled = !visible;
  elements.rejectBtn.disabled = !visible;
}

function showResult(data, isError = false) {
  if (data.input_mode) {
    currentInputMode = data.input_mode;
  }

  elements.resultPanel.classList.add("visible");
  elements.statusBar.classList.remove("success", "error", "review");

  if (isError) {
    elements.statusBar.classList.add("error");
    elements.statusTitle.textContent = "处理失败";
    elements.statusMeta.textContent = "";
    elements.errorBox.hidden = false;
    elements.errorBox.textContent = data.detail || data.output || "未知错误";
    elements.resultGrid.hidden = true;
    setApprovalVisible(false);
    setSteps(-1);
    return;
  }

  elements.errorBox.hidden = true;
  elements.resultGrid.hidden = false;
  elements.imageCard.innerHTML = renderImage(data);

  if (data.awaiting_approval) {
    currentThreadId = data.thread_id;
    elements.infoCard.innerHTML = renderEditableInfo(data);
    elements.statusBar.classList.add("review");
    elements.statusTitle.textContent = "待人工审核";
    elements.statusMeta.textContent =
      `耗时 ${Number(data.processing_time || 0).toFixed(1)} 秒 · 可直接修改信息后确认提交${batchStatusText(data)}`;
    setSteps(2);
    setApprovalVisible(true);
    return;
  }

  elements.infoCard.innerHTML = renderInfo(data);

  setApprovalVisible(false);

  if (data.success) {
    elements.statusBar.classList.add("success");
    const batchDone =
      data.input_mode === "excel" && data.total_plant_count > 1
        ? ` · 共 ${data.total_plant_count} 条全部完成`
        : "";
    elements.statusTitle.textContent = "百科植物上传成功";
    elements.statusMeta.textContent =
      `耗时 ${Number(data.processing_time || 0).toFixed(1)} 秒 · ID ${data.thread_id || ""}${batchDone}`;
    setSteps(getActiveSteps().length);
    elements.stepItems.forEach((item) => item.classList.add("done"));
    return;
  }

  elements.statusBar.classList.add("error");
  if (data.input_mode === "excel" && data.output) {
    elements.statusTitle.textContent = "Excel 导入失败";
  } else {
    elements.statusTitle.textContent = data.is_plant_found ? "流程未完成" : "未识别到有效植物";
  }
  elements.statusMeta.textContent = `耗时 ${Number(data.processing_time || 0).toFixed(1)} 秒${batchStatusText(data)}`;
  setSteps(-1);

  if (data.output && !data.is_fill_success) {
    elements.errorBox.hidden = false;
    elements.errorBox.textContent = data.output;
  }
}

function setLoading(loading) {
  elements.submitBtn.disabled = loading;
  elements.input.disabled = loading;
  elements.excelFile.disabled = loading;
  if (elements.skipApproval) elements.skipApproval.disabled = loading;
  elements.loading.classList.toggle("visible", loading);
}

function clearStepTimer() {
  if (stepTimer) {
    clearInterval(stepTimer);
    stepTimer = null;
  }
}

function updateExcelSubmitHint() {
  if (currentInputMode !== "excel") {
    elements.submitHint.textContent = "预计 1～3 分钟 · 生成与配图完成后需人工确认再提交";
    return;
  }
  elements.submitHint.textContent = isExcelAutoMode()
    ? "已开启跳过审核 · 将逐条补全、配图并直接填报至后台"
    : "按 Excel 行逐条补全、配图、人工审核、填报，并写入 plant_botany_records.xlsx";
}

function setInputMode(mode) {
  currentInputMode = mode;
  elements.modeTabs.forEach((tab) => {
    tab.classList.toggle("active", tab.dataset.mode === mode);
  });
  elements.textInputGroup.hidden = mode !== "text";
  elements.excelInputGroup.hidden = mode !== "excel";
  elements.submitBtn.textContent = mode === "excel" ? "开始批量处理" : "开始生成百科";
  updateExcelSubmitHint();
}

async function submitApproval(approved) {
  if (!currentThreadId) return;

  const payload = {
    thread_id: currentThreadId,
    approved,
  };

  if (approved) {
    const plantName = document.getElementById("edit-plant_chinese_name")?.value.trim();
    if (!plantName) {
      elements.errorBox.hidden = false;
      elements.errorBox.textContent = "植物中文名不能为空";
      return;
    }
    Object.assign(payload, collectPlantEdits());
  }

  setApprovalVisible(false);
  setLoading(true);
  elements.loadingText.textContent = approved ? "正在执行：自动填报..." : "正在取消...";
  setSteps(approved ? 3 : 2);

  try {
    const response = await fetch("/api/plant/approve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    const data = await response.json();
    if (!response.ok) {
      showResult(data, true);
      return;
    }

    showResult(data, false);
    if (!data.awaiting_approval) {
      currentThreadId = null;
    }
  } catch (error) {
    showResult({ detail: error.message || "网络请求失败" }, true);
  } finally {
    setLoading(false);
  }
}

elements.modeTabs.forEach((tab) => {
  tab.addEventListener("click", () => setInputMode(tab.dataset.mode || "text"));
});

elements.skipApproval?.addEventListener("change", updateExcelSubmitHint);

elements.chips.forEach((chip) => {
  chip.addEventListener("click", () => {
    elements.input.value = chip.dataset.plant || "";
    elements.input.focus();
  });
});

elements.approveBtn.addEventListener("click", () => submitApproval(true));
elements.rejectBtn.addEventListener("click", () => submitApproval(false));

elements.form.addEventListener("submit", async (event) => {
  event.preventDefault();

  currentThreadId = null;
  setLoading(true);
  elements.resultPanel.classList.remove("visible");
  clearStepTimer();

  if (currentInputMode === "excel") {
    const file = elements.excelFile.files?.[0];
    if (!file) {
      setLoading(false);
      elements.excelFile.focus();
      return;
    }

    elements.loadingText.textContent = isExcelAutoMode()
      ? "正在批量自动处理，请勿关闭页面..."
      : "正在执行：解析表格...";
    stepTimer = animateStepsWhileLoading(getActiveSteps().length - 2);

    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("skip_human_approval", isExcelAutoMode() ? "true" : "false");

      const response = await fetch("/api/plant/upload/excel", {
        method: "POST",
        body: formData,
      });

      const data = await response.json();
      if (!response.ok) {
        showResult(data, true);
        return;
      }

      showResult(data, false);
    } catch (error) {
      showResult({ detail: error.message || "网络请求失败" }, true);
    } finally {
      clearStepTimer();
      setLoading(false);
    }
    return;
  }

  const user_input = elements.input.value.trim();
  if (!user_input) {
    setLoading(false);
    elements.input.focus();
    return;
  }

  elements.loadingText.textContent = "正在执行：识别并生成...";
  stepTimer = animateStepsWhileLoading(1);

  try {
    const response = await fetch("/api/plant/upload", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_input }),
    });

    const data = await response.json();
    if (!response.ok) {
      showResult(data, true);
      return;
    }

    showResult(data, false);
  } catch (error) {
    showResult({ detail: error.message || "网络请求失败" }, true);
  } finally {
    clearStepTimer();
    setLoading(false);
  }
});

setInputMode("text");
updateExcelSubmitHint();
