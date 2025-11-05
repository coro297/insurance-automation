import importlib
from apps.router import bot

if __name__ == "__main__":
    print("Starting bot run...")
    try:
        # importlib.reload(bot) # Not strictly necessary for scheduled runs, but harmless
        bot.main()
    except Exception as e:
        print(f"AN ERROR OCCURRED: {e}")
    print("Bot run finished.")
