import os

class Config:
    # إعدادات تلقرام
    API_ID = int(os.environ.get("API_ID", 1234567))
    API_HASH = os.environ.get("API_HASH", "")
    BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
    
    # إعدادات الأمان
    MAX_LINKS = int(os.environ.get("MAX_LINKS_PER_REQUEST", 20))
    DELAY_SECONDS = int(os.environ.get("REQUEST_DELAY_SECONDS", 2))
    
    # السجل
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
    
    @classmethod
    def validate(cls):
        """التحقق من صحة الإعدادات"""
        errors = []
        
        if not cls.API_ID or cls.API_ID == 1234567:
            errors.append("API_ID غير صحيح")
        
        if not cls.API_HASH or cls.API_HASH == "your_api_hash_here":
            errors.append("API_HASH غير صحيح")
        
        if not cls.BOT_TOKEN or cls.BOT_TOKEN == "your_bot_token_here":
            errors.append("BOT_TOKEN غير صحيح")
        
        return errors