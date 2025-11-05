import time
import importlib
from apps.router import bot

if __name__ == "__main__":
    while True:
        print("Checking for new leads...")
        try:
            # --- DIAGNOSTIC STEP ---                                                                                      │
            # print("--- CODE THAT IS ABOUT TO RUN ---")            
            # with open("D:\\ArijeetTask_AllBots\\insurance-automation\\apps\\router\\insurers\\insurer_methaq.py", "r") as  
            # f:
       
                                                                                                                      
            #     print(f.read())                                                                                            
            # print("--- END OF CODE ---")                                                                                   
             # --- END DIAGNOSTIC STEP ---    
            importlib.reload(bot)
            bot.main()
        except Exception as e:
            print(f"AN ERROR OCCURRED: {e}")
        print("Waiting for 5 seconds before checking again...")
        time.sleep(5)
