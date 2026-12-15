import os


def add_item(item, items=[]):
    items.append(item)
    return items


def read_file(path):
    file = open(path, "r")
    return file.read()


def calculate_average(numbers):
    return sum(numbers) / len(numbers)


def execute_expression(user_input):
    return eval(user_input)


def parse_number(value):
    try:
        return int(value)
    except:
        pass


def calculate_total(prices):
    x = 0

    for p in prices:
        x += p

    return x