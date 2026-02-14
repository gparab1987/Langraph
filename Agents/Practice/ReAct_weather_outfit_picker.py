from dotenv import load_dotenv
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langgraph.graph.message import add_messages
from langgraph.graph import StateGraph, END, START
from langgraph.prebuilt import ToolNode
from typing import TypedDict, Annotated, Sequence
import requests

load_dotenv()

class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]

@tool
def get_weather(city: str):
    """
    Fetch the real-time weather for any city using the Open-Meteo API.
    """
    try:
        # 1. Geocoding: Get Lat/Long for the city
        geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={city}&count=1&language=en&format=json"
        geo_res = requests.get(geo_url).json()
        
        if not geo_res.get("results"):
            return f"I couldn't find a city named '{city}'. Please check the spelling."

        location = geo_res["results"][0]
        lat, lon = location["latitude"], location["longitude"]
        city_full_name = f"{location['name']}, {location.get('admin1', '')}, {location.get('country', '')}"

        # 2. Weather: Get current conditions
        weather_url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"f"&current_weather=true&temperature_unit=fahrenheit"
        weather_res = requests.get(weather_url).json()
        
        current = weather_res["current_weather"]
        temp = current["temperature"]
        wind = current["windspeed"]

        return (f"The current weather in {city_full_name} is {temp}°F. "
                f"Wind speed is {wind} km/h.")

    except Exception as e:
        return f"Error fetching weather: {str(e)}"


@tool
def suggest_outfit(temperature: float, wind_speed: float, precipitation: str = "none"):
    """
    Suggests detailed men's and women's outfits based on specific weather metrics.
    Parameters:
    - temperature: current temperature in Fahrenheit.
    - wind_speed: speed in km/h.
    - precipitation: 'rain', 'snow', or 'none'.
    """
    
    # 1. Define Style Logic
    if temperature < 50:
        styles = {
            "mens": "a heavy parka, thermal undershirt, chinos, and insulated boots.",
            "womens": "a long wool overcoat, fleece-lined leggings, a turtleneck, and leather boots."
        }
    elif 50 <= temperature < 68:
        styles = {
            "mens": "a denim or bomber jacket over a hoodie, slim-fit jeans, and sneakers.",
            "womens": "a stylish trench coat or oversized blazer, a light knit sweater, and loafers."
        }
    else:
        styles = {
            "mens": "a breathable linen shirt, cotton shorts, and comfortable sandals.",
            "womens": "a flowy sundress or a silk camisole with wide-leg trousers and open-toe shoes."
        }

    # 2. Shared Accessories Logic
    accessories = []
    if wind_speed > 25:
        accessories.append("a windbreaker or a scarf")
    if "rain" in precipitation.lower():
        accessories.append("a compact umbrella and a waterproof shell")

    acc_text = f"\nAccessories for both: {' and '.join(accessories)}." if accessories else ""
    
    return (
        f"For this weather ({temperature}°F):\n"
        f"- Men's Suggestion: {styles['mens']}\n"
        f"- Women's Suggestion: {styles['womens']}"
        f"{acc_text}"
    )

tools = [get_weather, suggest_outfit]

model = ChatOpenAI(model="gpt-4o").bind_tools(tools)

def model_call(state: AgentState) -> AgentState:
    system_prompt = SystemMessage(content=
        "You are my AI assistant, please answer my query to the best of your ability."
    )
    response = model.invoke([system_prompt] + state["messages"])
    return {"messages": [response]}

def should_continue(state: AgentState):
    messages = state["messages"]
    last_message = messages[-1]
    if not last_message.tool_calls:
        return "end"
    else:
        return "continue"

graph = StateGraph(AgentState)
graph.add_node("our_agent", model_call)
graph.add_node("tools", ToolNode(tools=tools))
graph.set_entry_point("our_agent")
graph.add_conditional_edges(
    "our_agent",
    should_continue,
    {
        "continue": "tools",
        "end": END,
    },
)
graph.add_edge("tools", "our_agent")
app = graph.compile()

def print_stream(stream):
    for s in stream:
        message = s["messages"][-1]
        if isinstance(message, tuple):
            print(message)
        else:
            message.pretty_print()

inputs = {"messages": [("user", "Pick and outfit for me based on the weather in Mumbai?")]}
print_stream(app.stream(inputs, stream_mode="values"))