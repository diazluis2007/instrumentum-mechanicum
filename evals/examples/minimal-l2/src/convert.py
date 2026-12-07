"""Temperature converter (example project of instrumentum)."""


# [fn:d990b2] celsius.transform: converts degrees Celsius to degrees Fahrenheit
#   type: public_surface · importance: high · effects: none · distinct_from: - · verification: tests/test_convert.py · requirement: 3d4db5
def celsius_to_fahrenheit(celsius: float) -> float:
    return celsius * 9 / 5 + 32


# [fn:17eac9] fahrenheit.transform: converts degrees Fahrenheit to degrees Celsius
#   type: domain · importance: medium · effects: none · distinct_from: - · verification: tests/test_convert.py · requirement: 9680ee
def fahrenheit_to_celsius(fahrenheit: float) -> float:
    return (fahrenheit - 32) * 5 / 9


# [fn:2abd46] fahrenheit.compute: converts degrees Fahrenheit to kelvin through Celsius
#   type: domain · importance: medium · effects: none · distinct_from: - · verification: tests/test_convert.py · requirement: ba46cb
def fahrenheit_to_kelvin(fahrenheit: float) -> float:
    return fahrenheit_to_celsius(fahrenheit) + 273.15
