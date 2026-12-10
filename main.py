import os
import json
from dotenv import load_dotenv
from openai import OpenAI
import gradio as gr
import sqlite3


# Initialization

load_dotenv(override=True)

openai_api_key = os.getenv('OPENAI_API_KEY')
if not openai_api_key:
    print("OPENAI_API_KEY is not set")
    
MODEL = "gpt-4.1-mini"
openai = OpenAI()



system_message = """
You are a helpful assistant for an Airline called FlightAI.
Give short, courteous answers, no more than 1 sentence.
Always be accurate. If you don't know the answer, say so.
"""





#inirialize DataBase 
DB = "prices.db"

def init_db():
    with sqlite3.connect(DB) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS prices (city TEXT PRIMARY KEY, price REAL)")
        conn.commit()

init_db()


def seed_db():
    initial_prices = {"london": 799, "paris": 899, "tokyo": 1420, "sydney": 2999}
    with sqlite3.connect(DB) as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO prices (city, price) VALUES (?, ?)",
            initial_prices.items(),
        )
        conn.commit()

seed_db()


# main functions 
def get_ticket_price(destination_city):
    with sqlite3.connect(DB) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT price FROM prices WHERE city = ?", (destination_city.lower(),))
        result = cursor.fetchone()
    return f"${result[0]:.2f}" if result else "Unknown"



def set_ticket_price(destination_city, price):
    if price <= 0:
        return "Invalid price: it must be greater than 0."
    with sqlite3.connect(DB) as conn:
        conn.execute(
            "INSERT INTO prices (city, price) VALUES (?, ?) "
            "ON CONFLICT(city) DO UPDATE SET price = excluded.price",
            (destination_city.lower(), price),
        )
        conn.commit()
    return f"Price for {destination_city} set to ${price:.2f}"
    
#tools


# And this is included in a list of tools:
price_function = {
    "name": "get_ticket_price",
    "description": "Get the price of a return ticket to the destination city.",
    "parameters": {
        "type": "object",
        "properties": {
            "destination_city": {
                "type": "string",
                "description": "The city that the customer wants to travel to",
            },
        },
        "required": ["destination_city"],
        "additionalProperties": False
    }
}


set_price_function = {
    "name": "set_ticket_price",
    "description": "Set or update the price of a return ticket to the destination city.",
    "parameters": {
        "type": "object",
        "properties": {
            "destination_city": {
                "type": "string",
                "description": "The city for which the ticket price should be set",
            },
            "price": {
                "type": "number",
                "description": "The new price of the return ticket (e.g. 799.99)",
            },
        }, 
        "required": ["destination_city", "price"],
        "additionalProperties": False
    }
}


available_tools = {
    "get_ticket_price": get_ticket_price,
    "set_ticket_price": set_ticket_price,
}




tools = [{"type": "function", "function": price_function},
         {"type": "function", "function": set_price_function}]


#get and set ticket price tools


#handling tool calls 
def handle_tool_calls(message):
    results = []
    for tool_call in message.tool_calls:
        name = tool_call.function.name
        try:
            args = json.loads(tool_call.function.arguments)
            if name not in available_tools:
                content = f"Unknown tool: {name}"
            else:
                content = str(available_tools[name](**args))
        except Exception as e:
            content = f"Error: {e}"

        results.append({
            "role": "tool",
            "content": content,
            "tool_call_id": tool_call.id
        })
    return results




# chat function

def chat(message, history):
    history = [{"role":h["role"], "content":h["content"]} for h in history]
    messages = [{"role": "system", "content": system_message}] + history + [{"role": "user", "content": message}]
    response = openai.chat.completions.create(model=MODEL, messages=messages, tools=tools)

    while response.choices[0].finish_reason=="tool_calls":
        message = response.choices[0].message
        responses = handle_tool_calls(message)
        messages.append(message)
        messages.extend(responses)
        response = openai.chat.completions.create(model=MODEL, messages=messages, tools=tools)
    
    return response.choices[0].message.content




if __name__ == "__main__":
 gr.ChatInterface(fn=chat, type="messages").launch()



