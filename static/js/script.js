const translations = {
    en: {
        home: "Home",
        about: "About Us",
        members: "Members",
        join: "Join Us",
        contact: "Contact",
        admin: "Admin Login",
        hero1: "A Platform for",
        hero2: "Young Voices",
        description: "Welcome to the official portal of Bharitya Yuva Party. Explore organization information, its stated vision, activities and membership details.",
        explore: "Explore About Us",
        membership: "Membership Information"
    },

    hi: {
        home: "होम",
        about: "हमारे बारे में",
        members: "सदस्य",
        join: "जुड़ें",
        contact: "संपर्क",
        admin: "एडमिन लॉगिन",
        hero1: "एक मंच",
        hero2: "युवा आवाज़ों के लिए",
        description: "भारतीय युवा पार्टी के आधिकारिक पोर्टल पर आपका स्वागत है। संगठन की जानकारी, उद्देश्य, गतिविधियों और सदस्यता के बारे में जानें।",
        explore: "हमारे बारे में जानें",
        membership: "सदस्यता की जानकारी"
    }
};

function changeLanguage(lang) {
    localStorage.setItem("bypLanguage", lang);

    document.querySelectorAll("[data-translate]").forEach(element => {
        const key = element.dataset.translate;

        if (translations[lang] && translations[lang][key]) {
            element.textContent = translations[lang][key];
        }
    });

    document.documentElement.lang = lang;
}

document.addEventListener("DOMContentLoaded", () => {
    changeLanguage(localStorage.getItem("bypLanguage") || "en");
});