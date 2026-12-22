# Buggy code

# Possible dividing by 0.
def calculate_average(numbers):
    total = 0
    for num in numbers:
        total += num
    return total / len(numbers)

# Raises exception if the user is None or has no 'name' key.
def get_user_name(user):
    return user["name"].upper()