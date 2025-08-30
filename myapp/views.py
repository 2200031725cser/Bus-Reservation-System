from datetime import datetime
from django.contrib import messages
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings

from .models import Bus, Book
from .forms import UserLoginForm, UserRegisterForm

# Razorpay imports
import razorpay
from razorpay.errors import SignatureVerificationError

# =====================
# Razorpay Client Init
# =====================
razorpay_client = razorpay.Client(
    auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
)

# =====================
# Home
# =====================
def home(request):
    if request.user.is_authenticated:
        return render(request, "myapp/home.html")
    return render(request, "myapp/signin.html")

# =====================
# Find Bus
# =====================
@login_required(login_url="signin")
def findbus(request):
    if request.method == "POST":
        try:
            source_r = request.POST.get("source")
            dest_r = request.POST.get("destination")
            date_r = datetime.strptime(request.POST.get("date"), "%Y-%m-%d").date()

            bus_list = Bus.objects.filter(
                source=source_r,
                dest=dest_r,
                date__year=date_r.year,
                date__month=date_r.month,
                date__day=date_r.day,
            )

            if bus_list.exists():
                return render(request, "myapp/list.html", {"bus_list": bus_list})

            return render(
                request,
                "myapp/findbus.html",
                {"error": "No available Bus Schedule for entered Route and Date"},
            )
        except Exception:
            return render(
                request,
                "myapp/findbus.html",
                {"error": "Invalid input. Please try again."},
            )
    return render(request, "myapp/findbus.html")

# =====================
# Booking (Create + Payment)
# =====================
@login_required(login_url="signin")
def bookings(request):
    if request.method == "POST":
        try:
            bus_id = request.POST.get("bus_id")
            seats_r = int(request.POST.get("no_seats"))
            bus = Bus.objects.get(id=bus_id)

            if bus.rem < seats_r:
                return render(
                    request,
                    "myapp/findbus.html",
                    {"error": "Sorry, not enough seats available."},
                )

            cost = seats_r * float(bus.price)

            # Create booking with pending status
            booking = Book.objects.create(
                name=request.user.username,
                email=request.user.email,
                userid=request.user.id,
                bus_name=bus.bus_name,
                source=bus.source,
                busid=bus.id,
                dest=bus.dest,
                price=bus.price,
                nos=seats_r,
                date=bus.date,
                time=bus.time,
                status="P",  # Pending
                amount=cost,
                paid=False,
            )

            # Redirect to payment page
            return redirect("payment")

        except Bus.DoesNotExist:
            return render(
                request, "myapp/findbus.html", {"error": "Bus not found."}
            )
        except Exception:
            return render(
                request,
                "myapp/findbus.html",
                {"error": "Something went wrong. Try again."},
            )
    return render(request, "myapp/findbus.html")

# =====================
# Payment Page (Razorpay Order)
# =====================
@login_required(login_url="signin")
def payment(request):
    booking = Book.objects.filter(userid=request.user.id, paid=False).last()
    if not booking:
        messages.error(request, "No active booking found.")
        return redirect("findbus")

    try:
        # Create Razorpay order
        payment_order = razorpay_client.order.create(
            {
                "amount": int(booking.amount * 100),  # amount in paise
                "currency": "INR",
                "payment_capture": "1",
            }
        )

        # Save Razorpay order_id
        booking.order_id = payment_order["id"]
        booking.save()

        return render(
            request,
            "myapp/payment.html",
            {
                "payment": booking,
                "order": payment_order,
                "razorpay_key_id": settings.RAZORPAY_KEY_ID,
            },
        )
    except Exception:
        messages.error(request, "Error creating payment order. Please try again.")
        return redirect("findbus")

# =====================
# Razorpay Payment Success Callback
# =====================
@csrf_exempt
def payment_success(request):
    if request.method == "POST":
        payment_id = request.POST.get("razorpay_payment_id")
        order_id = request.POST.get("razorpay_order_id")
        signature = request.POST.get("razorpay_signature")

        try:
            # Verify signature
            params_dict = {
                "razorpay_order_id": order_id,
                "razorpay_payment_id": payment_id,
                "razorpay_signature": signature,
            }
            razorpay_client.utility.verify_payment_signature(params_dict)

            # Update booking
            booking = Book.objects.get(order_id=order_id)
            bus = Bus.objects.get(id=booking.busid)

            if bus.rem >= booking.nos:
                bus.rem -= booking.nos
                bus.save()

            booking.payment_id = payment_id
            booking.paid = True
            booking.status = "B"  # Booked
            booking.save()

            return JsonResponse(
                {"status": "success", "order_id": order_id, "payment_id": payment_id}
            )
        except (Book.DoesNotExist, SignatureVerificationError):
            return JsonResponse({"status": "failed", "error": "Verification failed"}, status=400)
        except Exception as e:
            return JsonResponse({"status": "failed", "error": str(e)}, status=500)

    if request.method == "GET":
        order_id = request.GET.get("order_id")
        payment_id = request.GET.get("payment_id")
        try:
            booking = Book.objects.get(order_id=order_id, payment_id=payment_id)
            return render(request, "myapp/payment_success.html", {"payment": booking})
        except Book.DoesNotExist:
            return render(request, "myapp/payment_failed.html", {"order_id": order_id})

    return redirect("home")

# =====================
# Cancel Booking
# =====================
@login_required(login_url="signin")
def cancellings(request):
    if request.method == "POST":
        try:
            book = Book.objects.get(id=request.POST.get("bus_id"), userid=request.user.id)
            bus = Bus.objects.get(id=book.busid)

            if book.paid and book.nos > 0:
                bus.rem += book.nos
                bus.save()

            book.status = "C"
            book.nos = 0
            book.save()

            messages.success(request, "Booked Bus has been cancelled successfully.")
            return redirect("seebookings")

        except Book.DoesNotExist:
            return render(request, "myapp/error.html", {"error": "Booking not found."})
        except Exception:
            return render(request, "myapp/error.html", {"error": "Error while cancelling booking."})

    return render(request, "myapp/findbus.html")

# =====================
# View Bookings
# =====================
@login_required(login_url="signin")
def seebookings(request):
    book_list = Book.objects.filter(userid=request.user.id)
    if book_list.exists():
        return render(request, "myapp/booklist.html", {"book_list": book_list})
    return render(request, "myapp/findbus.html", {"error": "No buses booked."})

# =====================
# Signup / Signin / Signout
# =====================
def signup(request):
    if request.method == "POST":
        try:
            user = User.objects.create_user(
                username=request.POST.get("name"),
                email=request.POST.get("email"),
                password=request.POST.get("password"),
            )
            login(request, user)
            return render(request, "myapp/thank.html")
        except Exception:
            return render(request, "myapp/signup.html", {"error": "Provide valid credentials"})
    return render(request, "myapp/signup.html")


def signin(request):
    if request.method == "POST":
        user = authenticate(
            request,
            username=request.POST.get("name"),
            password=request.POST.get("password"),
        )
        if user:
            login(request, user)
            return render(request, "myapp/success.html", {"user": user})
        return render(request, "myapp/signin.html", {"error": "Provide valid credentials"})
    return render(request, "myapp/signin.html")


def signout(request):
    logout(request)
    return render(request, "myapp/signin.html", {"error": "You have been logged out"})

# =====================
# Success Page
# =====================
def success(request):
    return render(request, "myapp/success.html", {"user": request.user})
