function storeDrugChat(disease, drug, chatHistory) {
  try {
    // Get existing chats from localStorage
    let drugChats = JSON.parse(localStorage.getItem("drugChats") || "{}");

    // Create entry for this disease if it doesn't exist
    if (!drugChats[disease]) {
      drugChats[disease] = {};
    }

    // Store the chat history for this drug
    drugChats[disease][drug] = chatHistory;

    // Try to save to localStorage, but handle quota exceeded errors
    try {
      localStorage.setItem("drugChats", JSON.stringify(drugChats));
    } catch (e) {
      // If storage quota is exceeded, clear old chats
      if (
        e.name === "QuotaExceededError" ||
        e.code === 22 ||
        e.code === 1014 ||
        e.message === "The quota has been exceeded." ||
        // Safari specific error
        e.message === "QuotaExceededError"
      ) {
        console.warn(
          "Storage quota exceeded. Clearing older chats to make space."
        );

        // If we have multiple diseases, remove the oldest ones first
        const diseases = Object.keys(drugChats);
        if (diseases.length > 1) {
          // Remove the first disease (oldest) that's not the current one
          const oldestDisease = diseases.find((d) => d !== disease);
          if (oldestDisease) {
            delete drugChats[oldestDisease];
            console.log(`Removed chats for disease: ${oldestDisease}`);
          }
        } else {
          // We only have the current disease, so remove older drug chats
          const drugs = Object.keys(drugChats[disease]);
          if (drugs.length > 10) {
            // Remove the first 5 drugs (oldest) that are not the current one
            let count = 0;
            for (const oldDrug of drugs) {
              if (oldDrug !== drug && count < 5) {
                delete drugChats[disease][oldDrug];
                count++;
                console.log(`Removed chat for drug: ${oldDrug}`);
              }
            }
          }
        }

        // Try saving again
        try {
          localStorage.setItem("drugChats", JSON.stringify(drugChats));
        } catch (e2) {
          // If still failing, just save the current chat
          const singleDrugChat = {};
          singleDrugChat[disease] = {};
          singleDrugChat[disease][drug] = chatHistory;
          localStorage.setItem("drugChats", JSON.stringify(singleDrugChat));
          console.warn(
            "Cleared all previous chats due to storage limitations."
          );
        }
      } else {
        // For other errors, just log them
        console.error("Error storing chat:", e);
      }
    }
  } catch (err) {
    console.error("Error in storeDrugChat:", err);
  }
}

function retrieveDrugChat(disease, drug) {
  try {
    const drugChats = JSON.parse(localStorage.getItem("drugChats") || "{}");
    if (drugChats[disease] && drugChats[disease][drug]) {
      return drugChats[disease][drug];
    }
  } catch (err) {
    console.error("Error retrieving drug chat:", err);
  }
  return [];
}
