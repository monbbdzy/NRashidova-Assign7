document.querySelectorAll(".addToCartForm").forEach((form) => {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();                      // stop the page reloading
    const button = form.querySelector("button");

    const response = await fetch(form.action, {
      method: "POST",
      body: new FormData(form),                  // sends the hidden bookId
      headers: { "X-Requested-With": "fetch" },  // lets Flask know it's JS
    });

    if (!response.ok) {                          // something broke: do it the old way
      form.submit();
      return;
    }

    const data = await response.json();
    document.getElementById("cartCount").textContent =
      `${data.count} item${data.count === 1 ? "" : "s"}`;

    button.textContent = "Added ✓";
    setTimeout(() => (button.textContent = "Add to cart"), 1200);
  });
});