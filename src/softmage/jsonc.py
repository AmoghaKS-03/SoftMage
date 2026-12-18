import json


def loads(text: str):
    cleaned = []
    quote = False
    escaped = False
    index = 0
    while index < len(text):
        char = text[index]
        following = text[index + 1] if index + 1 < len(text) else ""
        if quote:
            cleaned.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quote = False
        elif char == '"':
            quote = True
            cleaned.append(char)
        elif char == "/" and following in ("/", "*"):
            end = "\n" if following == "/" else "*/"
            index += 2
            while index < len(text) and (text[index] != end if end == "\n" else text[index:index + 2] != end):
                if text[index] == "\n":
                    cleaned.append("\n")
                else:
                    cleaned.append(" ")
                index += 1
            if end == "*/":
                if index == len(text):
                    raise json.JSONDecodeError("Unterminated comment", text, index)
                index += 1
        else:
            cleaned.append(char)
        index += 1

    text = "".join(cleaned)
    cleaned = []
    quote = False
    escaped = False
    index = 0
    while index < len(text):
        char = text[index]
        if quote:
            cleaned.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quote = False
        elif char == '"':
            quote = True
            cleaned.append(char)
        elif char == ",":
            following = index + 1
            while following < len(text) and text[following].isspace():
                following += 1
            if following == len(text) or text[following] not in "}]":
                cleaned.append(char)
        else:
            cleaned.append(char)
        index += 1
    return json.loads("".join(cleaned))
