document.addEventListener("DOMContentLoaded", () => {
  const activitiesList = document.getElementById("activities-list");
  const activitySelect = document.getElementById("activity");
  const signupForm = document.getElementById("signup-form");
  const messageDiv = document.getElementById("message");
  const loginForm = document.getElementById("login-form");
  const logoutButton = document.getElementById("logout-button");
  const authStatus = document.getElementById("auth-status");
  const authMessage = document.getElementById("auth-message");
  const signupContainer = document.getElementById("signup-container");
  let currentUser = { authenticated: false, role: "guest" };
  let authCheckFailed = false;

  function canManageActivities() {
    return (
      !authCheckFailed &&
      currentUser.authenticated &&
      ["teacher", "administrator"].includes(currentUser.role)
    );
  }

  function updateAuthorizationUI() {
    const authenticated = currentUser.authenticated;
    signupContainer.classList.toggle("hidden", !canManageActivities());
    loginForm.classList.toggle("hidden", authenticated);
    logoutButton.classList.toggle("hidden", !authenticated);

    if (authCheckFailed) {
      authStatus.textContent = "Unable to verify sign-in status. Activity changes are disabled.";
      authStatus.className = "error";
    } else if (authenticated) {
      authStatus.textContent = `Signed in as ${currentUser.email} (${currentUser.role}).`;
      authStatus.className = "";
    } else {
      authStatus.textContent =
        "Browsing as a guest. Sign in as a teacher or administrator to manage registrations.";
      authStatus.className = "";
    }
  }

  function showAuthMessage(text, className) {
    authMessage.textContent = text;
    authMessage.className = `message ${className}`;
  }

  async function fetchAuthenticationStatus() {
    try {
      const response = await fetch("/auth/me");
      if (!response.ok) {
        throw new Error("Unable to verify sign-in status");
      }
      currentUser = await response.json();
      authCheckFailed = false;
    } catch (error) {
      currentUser = { authenticated: false, role: "guest" };
      authCheckFailed = true;
      console.error("Error checking authentication:", error);
    }
    updateAuthorizationUI();
  }

  // Function to fetch activities from API
  async function fetchActivities() {
    try {
      const response = await fetch("/activities");
      if (!response.ok) {
        throw new Error("Unable to load activities");
      }
      const activities = await response.json();

      // Clear loading message
      activitiesList.innerHTML = "";
      while (activitySelect.options.length > 1) {
        activitySelect.remove(1);
      }

      // Populate activities list
      Object.entries(activities).forEach(([name, details]) => {
        const activityCard = document.createElement("div");
        activityCard.className = "activity-card";

        const spotsLeft =
          details.max_participants - details.participants.length;

        activityCard.innerHTML = `
          <h4>${name}</h4>
          <p>${details.description}</p>
          <p><strong>Schedule:</strong> ${details.schedule}</p>
          <p><strong>Availability:</strong> ${spotsLeft} spots left</p>
        `;

        const participantsContainer = document.createElement("div");
        participantsContainer.className = "participants-container";
        if (details.participants.length > 0) {
          const participantsSection = document.createElement("div");
          participantsSection.className = "participants-section";
          const participantsHeading = document.createElement("h5");
          participantsHeading.textContent = "Participants:";
          const participantsList = document.createElement("ul");
          participantsList.className = "participants-list";

          details.participants.forEach((email) => {
            const participantItem = document.createElement("li");
            const participantEmail = document.createElement("span");
            participantEmail.className = "participant-email";
            participantEmail.textContent = email;
            participantItem.appendChild(participantEmail);

            if (canManageActivities()) {
              const removeButton = document.createElement("button");
              removeButton.className = "delete-btn";
              removeButton.dataset.activity = name;
              removeButton.dataset.email = email;
              removeButton.textContent = "❌";
              participantItem.appendChild(removeButton);
            }

            participantsList.appendChild(participantItem);
          });

          participantsSection.append(participantsHeading, participantsList);
          participantsContainer.appendChild(participantsSection);
        } else {
          const emptyMessage = document.createElement("p");
          const emptyMessageText = document.createElement("em");
          emptyMessageText.textContent = "No participants yet";
          emptyMessage.appendChild(emptyMessageText);
          participantsContainer.appendChild(emptyMessage);
        }
        activityCard.appendChild(participantsContainer);
        activitiesList.appendChild(activityCard);

        // Add option to select dropdown
        const option = document.createElement("option");
        option.value = name;
        option.textContent = name;
        activitySelect.appendChild(option);
      });

      // Add event listeners to delete buttons
      document.querySelectorAll(".delete-btn").forEach((button) => {
        button.addEventListener("click", handleUnregister);
      });
    } catch (error) {
      activitiesList.innerHTML =
        "<p>Failed to load activities. Please try again later.</p>";
      console.error("Error fetching activities:", error);
    }
  }

  // Handle unregister functionality
  async function handleUnregister(event) {
    const button = event.target;
    const activity = button.getAttribute("data-activity");
    const email = button.getAttribute("data-email");

    try {
      const response = await fetch(
        `/activities/${encodeURIComponent(
          activity
        )}/unregister?email=${encodeURIComponent(email)}`,
        {
          method: "DELETE",
        }
      );

      const result = await response.json();

      if (response.ok) {
        messageDiv.textContent = result.message;
        messageDiv.className = "success";

        // Refresh activities list to show updated participants
        fetchActivities();
      } else {
        messageDiv.textContent = result.detail || "An error occurred";
        messageDiv.className = "error";
      }

      messageDiv.classList.remove("hidden");

      // Hide message after 5 seconds
      setTimeout(() => {
        messageDiv.classList.add("hidden");
      }, 5000);
    } catch (error) {
      messageDiv.textContent = "Failed to unregister. Please try again.";
      messageDiv.className = "error";
      messageDiv.classList.remove("hidden");
      console.error("Error unregistering:", error);
    }
  }

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const email = document.getElementById("login-email").value;
    const password = document.getElementById("login-password").value;

    try {
      const response = await fetch("/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.detail || "Unable to sign in");
      }

      loginForm.reset();
      showAuthMessage("Signed in successfully.", "success");
      await fetchAuthenticationStatus();
      await fetchActivities();
    } catch (error) {
      showAuthMessage(error.message || "Unable to sign in.", "error");
    }
  });

  logoutButton.addEventListener("click", async () => {
    try {
      const response = await fetch("/auth/logout", { method: "POST" });
      if (!response.ok) {
        throw new Error("Unable to sign out");
      }
      showAuthMessage("Signed out.", "success");
      await fetchAuthenticationStatus();
      await fetchActivities();
    } catch (error) {
      showAuthMessage(error.message || "Unable to sign out.", "error");
    }
  });

  // Handle form submission
  signupForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const email = document.getElementById("email").value;
    const activity = document.getElementById("activity").value;

    try {
      const response = await fetch(
        `/activities/${encodeURIComponent(
          activity
        )}/signup?email=${encodeURIComponent(email)}`,
        {
          method: "POST",
        }
      );

      const result = await response.json();

      if (response.ok) {
        messageDiv.textContent = result.message;
        messageDiv.className = "success";
        signupForm.reset();

        // Refresh activities list to show updated participants
        fetchActivities();
      } else {
        messageDiv.textContent = result.detail || "An error occurred";
        messageDiv.className = "error";
      }

      messageDiv.classList.remove("hidden");

      // Hide message after 5 seconds
      setTimeout(() => {
        messageDiv.classList.add("hidden");
      }, 5000);
    } catch (error) {
      messageDiv.textContent = "Failed to sign up. Please try again.";
      messageDiv.className = "error";
      messageDiv.classList.remove("hidden");
      console.error("Error signing up:", error);
    }
  });

  // Initialize app
  async function initialize() {
    await fetchAuthenticationStatus();
    await fetchActivities();
  }

  initialize();
});
