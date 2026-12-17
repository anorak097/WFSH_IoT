#include <LiquidCrystal_I2C.h>

LiquidCrystal_I2C lcd(0x27, 16, 2);

void setup()
{
    Serial.begin(115200);
    lcd.init();
    lcd.backlight();
    lcd.setCursor(0, 0);
    lcd.print("First Line");
    lcd.setCursor(0, 1);
    lcd.print("Second Line");
    Serial.println("Commands: P1<text>, P2<text>, clear");
}

void loop()
{
    if (!Serial.available())return;
    String input = Serial.readStringUntil('\n');
    input.replace("\r", "");
    if (input.length() >= 2 && input[0] == 'P' && isDigit(input[1])){
        int line = input[1] - '0';
        if (line == 1 || line == 2){
            lcd.setCursor(0, line - 1);
            String msg = input.substring(2);
            Serial.println(msg);
            lcd.print(msg);
        }
        else{
            Serial.println("Invalid line number");
        }
    }
    else if (input == "clear"){
        lcd.clear();
        Serial.println("Cleared");
    }
    else{
        Serial.println("Unknown command");
    }
}
