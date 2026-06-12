const MENU_ID = "add-to-my-vocabulary";

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: MENU_ID,
    title: "Добавить в мой словарь",
    contexts: ["selection"]
  });
});

chrome.contextMenus.onClicked.addListener(async (info) => {
  if (info.menuItemId !== MENU_ID) {
    return;
  }

  const selectedText = (info.selectionText || "").trim();
  if (!selectedText) {
    return;
  }

  try {
    const response = await fetch("https://vocab-eco-production.up.railway.app/add-word", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({ word: selectedText })
    });

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(errorText || "Request failed");
    }
  } catch (error) {
    console.error("Не удалось добавить слово:", error);
  }
});
