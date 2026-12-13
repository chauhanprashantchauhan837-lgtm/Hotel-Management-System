import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
import sqlite3
from datetime import datetime

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas



DB_NAME = "hotel.db"


class HotelDatabase:
    def __init__(self, db_name=DB_NAME):
        self.conn = sqlite3.connect(db_name)
        self.create_tables()
        self.add_default_rooms()

    def create_tables(self):
        cursor = self.conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS rooms (
                room_no INTEGER PRIMARY KEY,
                room_type TEXT NOT NULL,
                price REAL NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                booking_id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                room_no INTEGER NOT NULL,
                check_in TEXT NOT NULL,
                check_out TEXT NOT NULL,
                amount REAL NOT NULL,
                FOREIGN KEY(room_no) REFERENCES rooms(room_no)
            )
        """)

        self.conn.commit()

    def add_default_rooms(self):
        rooms = [
            (101, "Single", 1000),
            (102, "Single", 1000),
            (103, "Double", 1500),
            (104, "Double", 1500),
            (105, "Deluxe", 2500),
            (106, "Deluxe", 2500)
        ]

        cursor = self.conn.cursor()
        for room in rooms:
            cursor.execute(
                "INSERT OR IGNORE INTO rooms(room_no, room_type, price) VALUES (?, ?, ?)",
                room
            )
        self.conn.commit()

    def get_rooms(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT room_no, room_type, price FROM rooms ORDER BY room_no")
        return cursor.fetchall()

    def get_room(self, room_no):
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT room_no, room_type, price FROM rooms WHERE room_no = ?",
            (room_no,)
        )
        return cursor.fetchone()

    
    def is_available(self, room_no, check_in, check_out,
                     exclude_booking_id=None):
        cursor = self.conn.cursor()

        query = """
            SELECT booking_id FROM bookings
            WHERE room_no = ?
            AND check_in < ?
            AND check_out > ?
        """
        params = [room_no, check_out, check_in]

        if exclude_booking_id is not None:
            query += " AND booking_id != ?"
            params.append(exclude_booking_id)

        cursor.execute(query, params)
        return cursor.fetchone() is None


    def add_booking(self, customer_name, phone, room_no, check_in, check_out, amount):
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO bookings
            (customer_name, phone, room_no, check_in, check_out, amount)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (customer_name, phone, room_no, check_in, check_out, amount))
        self.conn.commit()

     
    def update_booking(self, booking_id, customer_name, phone,
                       check_in, check_out, amount):
        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE bookings
            SET customer_name = ?,
                phone = ?,
                check_in = ?,
                check_out = ?,
                amount = ?
            WHERE booking_id = ?
        """, (
            customer_name, phone, check_in,
            check_out, amount, booking_id
        ))
        self.conn.commit()
        return cursor.rowcount > 0
    
    def get_bookings(self):
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT booking_id, customer_name, phone,
                   room_no, check_in, check_out, amount
            FROM bookings
            ORDER BY booking_id DESC
        """)
        return cursor.fetchall()



    def cancel_booking(self, booking_id):
        cursor = self.conn.cursor()
        cursor.execute(
            "DELETE FROM bookings WHERE booking_id = ?",
            (booking_id,)
        )
        self.conn.commit()

    def close(self):
        self.conn.close()


class HotelBookingApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Hotel Room Booking System")
        self.root.geometry("900x650")
        self.root.resizable(False, False)

        self.db = HotelDatabase()

        self.name_var = tk.StringVar()
        self.phone_var = tk.StringVar()
        self.room_var = tk.StringVar()
        self.type_var = tk.StringVar()
        self.price_var = tk.StringVar()
        self.checkin_var = tk.StringVar()
        self.checkout_var = tk.StringVar()
        self.amount_var = tk.StringVar()

        self.create_gui()
        self.load_rooms()

        self.root.protocol("WM_DELETE_WINDOW", self.close_app)

    def create_gui(self):
        title = tk.Label(
            self.root,
            text="HOTEL ROOM BOOKING SYSTEM",
            font=("Arial", 22, "bold")
        )
        title.pack(pady=15)

        form = tk.LabelFrame(
            self.root,
            text="Booking Form",
            font=("Arial", 12, "bold"),
            padx=15,
            pady=15
        )
        form.pack(fill="x", padx=25)

        tk.Label(form, text="Customer Name").grid(row=0, column=0, padx=10, pady=8, sticky="w")
        tk.Entry(form, textvariable=self.name_var, width=28).grid(row=0, column=1, padx=10, pady=8)

        tk.Label(form, text="Phone Number").grid(row=0, column=2, padx=10, pady=8, sticky="w")
        tk.Entry(form, textvariable=self.phone_var, width=28).grid(row=0, column=3, padx=10, pady=8)

        tk.Label(form, text="Room Number").grid(row=1, column=0, padx=10, pady=8, sticky="w")
        self.room_combo = ttk.Combobox(
            form,
            textvariable=self.room_var,
            width=25,
            state="readonly"
        )
        self.room_combo.grid(row=1, column=1, padx=10, pady=8)
        self.room_combo.bind("<<ComboboxSelected>>", self.room_selected)

        tk.Label(form, text="Room Type").grid(row=1, column=2, padx=10, pady=8, sticky="w")
        tk.Entry(form, textvariable=self.type_var, width=28, state="readonly").grid(
            row=1, column=3, padx=10, pady=8
        )

        tk.Label(form, text="Room Price / Day").grid(row=2, column=0, padx=10, pady=8, sticky="w")
        tk.Entry(form, textvariable=self.price_var, width=28, state="readonly").grid(
            row=2, column=1, padx=10, pady=8
        )

        tk.Label(form, text="Check-in (YYYY-MM-DD)").grid(row=2, column=2, padx=10, pady=8, sticky="w")
        tk.Entry(form, textvariable=self.checkin_var, width=28).grid(
            row=2, column=3, padx=10, pady=8
        )

        tk.Label(form, text="Check-out (YYYY-MM-DD)").grid(row=3, column=0, padx=10, pady=8, sticky="w")
        tk.Entry(form, textvariable=self.checkout_var, width=28).grid(
            row=3, column=1, padx=10, pady=8
        )

        tk.Label(form, text="Total Amount").grid(row=3, column=2, padx=10, pady=8, sticky="w")
        tk.Entry(form, textvariable=self.amount_var, width=28, state="readonly").grid(
            row=3, column=3, padx=10, pady=8
        )

        buttons = tk.Frame(self.root)
        buttons.pack(pady=15)

        tk.Button(
            buttons, text="Check Availability", width=18,
            command=self.check_availability
        ).grid(row=0, column=0, padx=5)

        tk.Button(
            buttons, text="Calculate Bill", width=18,
            command=self.calculate_bill
        ).grid(row=0, column=1, padx=5)

        tk.Button(
            buttons, text="Book Room", width=18,
            command=self.book_room
        ).grid(row=0, column=2, padx=5)

        tk.Button(
            buttons, text="Clear", width=18,
            command=self.clear_form
        ).grid(row=0, column=3, padx=5)

        tk.Button(
            buttons, text="View Bookings", width=18,
            command=self.view_bookings
        ).grid(row=1, column=1, columnspan=2, pady=10)

        info = tk.Label(
            self.root,
            text="Date format: YYYY-MM-DD   |   Example: 2026-10-10",
            font=("Arial", 10)
        )
        info.pack()

        self.status = tk.Label(
            self.root,
            text="Ready",
            font=("Arial", 11, "bold")
        )
        self.status.pack(pady=8)

    def load_rooms(self):
        rooms = self.db.get_rooms()
        self.room_combo["values"] = [str(room[0]) for room in rooms]

     
    def room_selected(self, event=None):
        room_no = self.room_var.get()

        if not room_no:
            return

        room = self.db.get_room(int(room_no))

        if room:
            self.type_var.set(room[1])
            self.price_var.set(str(room[2]))

            check_in = self.checkin_var.get().strip()
            check_out = self.checkout_var.get().strip()

            if check_in and check_out:
                self.calculate_bill(silent=True)
            else:
                self.amount_var.set("")


    def validate_dates(self):
        check_in = self.checkin_var.get().strip()
        check_out = self.checkout_var.get().strip()

        try:
            in_date = datetime.strptime(check_in, "%Y-%m-%d")
            out_date = datetime.strptime(check_out, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror(
                "Invalid Date",
                "Please enter dates in YYYY-MM-DD format."
            )
            return None

        if out_date <= in_date:
            messagebox.showerror(
                "Invalid Dates",
                "Check-out date must be after check-in date."
            )
            return None

        return in_date, out_date

    def calculate_bill(self, silent=False):
        if not self.price_var.get():
            if not silent:
                messagebox.showwarning("Room Required", "Please select a room.")
            return False

        dates = self.validate_dates()
        if not dates:
            return False

        in_date, out_date = dates
        days = (out_date - in_date).days
        price = float(self.price_var.get())
        total = days * price

        self.amount_var.set(f"{total:.2f}")
        return True

    def check_availability(self):
        if not self.room_var.get():
            messagebox.showwarning("Room Required", "Please select a room.")
            return

        dates = self.validate_dates()
        if not dates:
            return

        check_in = self.checkin_var.get()
        check_out = self.checkout_var.get()

        available = self.db.is_available(
            int(self.room_var.get()),
            check_in,
            check_out
        )

        if available:
            self.status.config(text="Room is AVAILABLE")
            messagebox.showinfo("Availability", "Room is available for these dates.")
        else:
            self.status.config(text="Room is NOT AVAILABLE")
            messagebox.showerror("Availability", "Room is already booked for these dates.")

    def book_room(self):
        name = self.name_var.get().strip()
        phone = self.phone_var.get().strip()
        room_no = self.room_var.get()

        if not name or not phone or not room_no:
            messagebox.showwarning(
                "Missing Details",
                "Please enter customer name, phone number and room number."
            )
            return

        if not phone.isdigit() or len(phone) != 10:
            messagebox.showwarning(
                "Invalid Phone",
                "Please enter a valid 10-digit phone number."
            )
            return

        dates = self.validate_dates()
        if not dates:
            return

        if not self.calculate_bill(silent=True):
            return

        check_in = self.checkin_var.get()
        check_out = self.checkout_var.get()

        if not self.db.is_available(int(room_no), check_in, check_out):
            messagebox.showerror(
                "Booking Failed",
                "This room is already booked for the selected dates."
            )
            return

        amount = float(self.amount_var.get())

        self.db.add_booking(
            name,
            phone,
            int(room_no),
            check_in,
            check_out,
            amount
        )

        messagebox.showinfo(
            "Success",
            f"Room {room_no} booked successfully!\nTotal Amount: ₹{amount:.2f}"
        )

        self.status.config(text="Booking completed successfully")
        self.clear_form()

     
    def view_bookings(self):
        window = tk.Toplevel(self.root)
        window.title("All Bookings")
        window.geometry("950x450")

        columns = (
            "ID", "Name", "Phone", "Room","Room Type",
            "Check In", "Check Out", "Amount"
        )

        tree = ttk.Treeview(
            window, columns=columns, show="headings"
        )
        
        self.tree = tree

        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=110, anchor="center")

        tree.pack(fill="both", expand=True, padx=10, pady=10)

        
        def load_bookings():
            for item in tree.get_children():
                tree.delete(item)

            for booking in self.db.get_bookings():
                room = self.db.get_room(booking[3])
                room_type = room[1] if room else "N/A"

                values = (
                    booking[0],  # ID
                    booking[1],  # Name
                    booking[2],  # Phone
                    booking[3],  # Room Number
                    room_type,   # Room Type
                    booking[4],  # Check In
                    booking[5],  # Check Out
                    booking[6]   # Amount
                )

                tree.insert("", "end", values=values)


        def update_selected():
            selected = tree.selection()

            if not selected:
                messagebox.showwarning(
                    "Warning", "Please select a booking first."
                )
                return

            values = tree.item(selected[0], "values")
            booking_id = values[0]

            name = simpledialog.askstring(
                "Update Booking", "Enter customer name:",
                initialvalue=values[1], parent=window
            )
            if name is None:
                return

            phone = simpledialog.askstring(
                "Update Booking", "Enter phone number:",
                initialvalue=values[2], parent=window
            )
            if phone is None:
                return

            check_in = simpledialog.askstring(
                "Update Booking", "Check-in (YYYY-MM-DD):",
                initialvalue=values[5], parent=window
            )
            if check_in is None:
                return

            check_out = simpledialog.askstring(
                "Update Booking", "Check-out (YYYY-MM-DD):",
                initialvalue=values[6], parent=window
            )
            if check_out is None:
                return

            try:
                from datetime import datetime

                in_date = datetime.strptime(check_in, "%Y-%m-%d")
                out_date = datetime.strptime(check_out, "%Y-%m-%d")

                if out_date <= in_date:
                    messagebox.showerror(
                        "Error", "Check-out must be after check-in."
                    )
                    return

                if not name.strip() or not phone.strip():
                    messagebox.showerror(
                        "Error", "Name and phone cannot be empty."
                    )
                    return

            except ValueError:
                messagebox.showerror(
                    "Error", "Use date format YYYY-MM-DD."
                )
                return

            room_no = values[3]

            if not self.db.is_available(
                room_no, check_in, check_out,
                exclude_booking_id=booking_id
            ):
                messagebox.showerror(
                    "Room Unavailable",
                    "This room is already booked for these dates."
                )
                return

            room = self.db.get_room(room_no)
            days = (out_date - in_date).days
            amount = days * room[2]

            success = self.db.update_booking(
                booking_id, name.strip(), phone.strip(),
                check_in, check_out, amount
            )

            if success:
                messagebox.showinfo(
                    "Success", "Booking updated successfully!"
                )
                load_bookings()
            else:
                messagebox.showerror(
                    "Error", "Booking could not be updated."
                )

         
        def cancel_selected():
            selected = tree.selection()

            if not selected:
                messagebox.showwarning(
                    "Warning",
                    "Please select a booking first."
                )
                return

            values = tree.item(selected[0], "values")
            booking_id = int(values[0])

            confirm = messagebox.askyesno(
                "Confirm Cancellation",
                f"Cancel booking #{booking_id}?"
            )

            if confirm:
                self.db.cancel_booking(booking_id)
                load_bookings()
                messagebox.showinfo(
                    "Success",
                    "Booking cancelled successfully."
                )

        button_frame = ttk.Frame(window)
        button_frame.pack(pady=8)

        ttk.Button(
            button_frame,
            text="Update Selected Booking",
            command=update_selected
        ).pack(side="left", padx=5)

        ttk.Button(
            button_frame,
            text="Cancel Selected Booking",
            command=cancel_selected
        ).pack(side="left", padx=5)

        ttk.Button(
            button_frame,
            text="Generate PDF Bill",
            command=self.generate_pdf_bill
        ).pack(side="left", padx=5)

        load_bookings()

    def clear_form(self):
        self.name_var.set("")
        self.phone_var.set("")
        self.room_var.set("")
        self.type_var.set("")
        self.price_var.set("")
        self.checkin_var.set("")
        self.checkout_var.set("")
        self.amount_var.set("")
        self.status.config(text="Ready")

    
    def generate_pdf_bill(self):
        if not self.tree.selection():
            messagebox.showwarning(
                "Select Booking",
                "Please select a booking first."
            )
            return

        selected = self.tree.selection()[0]
        values = self.tree.item(selected, "values")

        booking_id = values[0]
        customer_name = values[1]
        phone = values[2]
        room_no = values[3]
        room_type = values[4]
        check_in = values[5]
        check_out = values[6]
        amount = values[7]

        file_path = filedialog.asksaveasfilename(
            title="Save Hotel Bill",
            defaultextension=".pdf",
            initialfile=f"Hotel_Bill_{booking_id}.pdf",
            filetypes=[("PDF Files", "*.pdf")]
        )

        if not file_path:
            return

        try:
            pdf = canvas.Canvas(file_path, pagesize=A4)
            width, height = A4

            pdf.setTitle(f"Hotel Bill {booking_id}")

            pdf.setFont("Helvetica-Bold", 20)
            pdf.drawCentredString(
                width / 2, height - 70,
                "HOTEL ROOM BOOKING SYSTEM"
            )

            pdf.setFont("Helvetica-Bold", 15)
            pdf.drawCentredString(
                width / 2, height - 105,
                "CUSTOMER BILL"
            )

            pdf.line(50, height - 125, width - 50, height - 125)

            details = [
                ("Booking ID", booking_id),
                ("Customer Name", customer_name),
                ("Phone Number", phone),
                ("Room Number", room_no),
                ("Room Type", room_type),
                ("Check-in Date", check_in),
                ("Check-out Date", check_out),
            ]

            y = height - 165

            for label, value in details:
                pdf.setFont("Helvetica-Bold", 12)
                pdf.drawString(70, y, f"{label}:")
                pdf.setFont("Helvetica", 12)
                pdf.drawString(230, y, str(value))
                y -= 30

            pdf.line(70, y, width - 70, y)
            y -= 35

            pdf.setFont("Helvetica-Bold", 16)
            pdf.drawString(
                70, y, f"Total Amount: Rs. {float(amount):.2f}"
            )

            pdf.setFont("Helvetica", 10)
            pdf.drawCentredString(
                width / 2, 70,
                "Thank you for choosing our hotel!"
            )

            pdf.save()

            messagebox.showinfo(
                "Success",
                f"PDF bill saved successfully!\n{file_path}"
            )

        except Exception as error:
            messagebox.showerror("PDF Error", str(error))
    

    def close_app(self):
        self.db.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = HotelBookingApp(root)
    root.mainloop()
